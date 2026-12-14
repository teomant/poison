"""Paired information variants; preserves orders, dishes, time-indexed role conditions.
Public levels: sparse/medium/rich. Private levels: sparse/medium/rich.
No changes to runtime or game mechanics. Run from any directory.
"""
import copy, json, random, itertools, collections, math, argparse
from generate_drama import R, dump, snapshot, desc, food, ROLES
from validate_drama import belief_track, schema_for
from drama_content import FOOD_START, FOREIGN
import numpy as np
import jsonschema

LEVELS=('sparse','medium','rich')
# Public preferences denote deterministic yes/no and unresolved ('neutral').
# Private hints are useful food facts at the time of the auction, not extra role clues.
PUBLIC={'sparse':(1,1),'medium':(2,1),'rich':(3,2)}
MIXED={
 'opening_court':(('sparse','medium','rich','rich'),('rich','rich','medium','sparse')),
 'closing_court':(('rich','medium','sparse','sparse'),('sparse','medium','rich','rich')),
 'waves':(('medium','sparse','rich','medium'),('medium','rich','sparse','rich'))}

PAUSE=[
'Распорядитель велел не спешить с поклонами. Иногда пауза говорит больше самого тоста.',
'Среди шума чаш особенно легко пропустить тихое слово. Сохрани прежние письма.',
'Мои люди пока не сообщают ничего нового. Не принимай их молчание за перемену наших договорённостей.',
'Слова, сказанные прежде, остаются в силе. При дворе терпение ценят не меньше решимости.',
'В галерее уже меняют свечи. Помни, зачем ты здесь.',
'Служитель ушёл с пустым подносом. На этот раз я не стану отвлекать тебя подробностями.']
FOREIGN_PAUSE=['Чужая печать на сгибе бумаги. Письмо, похоже, передали не тому слуге.','Письмо сложено иначе, чем прежние. Его печать тебе незнакома.']
# Preserve food paragraphs based on the exact template prefix, rather than editing role clauses.
def variant(base, public, private, mixed=None):
    s=copy.deepcopy(base);seed=base['source']['seed'];r=random.Random(seed+90210);G=[g['id'] for g in s['guests']];names={g['id']:g['name'] for g in s['guests']};D=len(s['dishes']);N=len(G);L=s['rules']['stage_lengths'];starts={1,1+L[0],1+sum(L[:2]),1+sum(L[:3])};tw=s['source']['twist_before_dish']
    if mixed:
        public_seq,private_seq=MIXED[mixed];suffix='-M'+str(list(MIXED).index(mixed)+1)
    else:
        public_seq,private_seq=(public,)*4,(private,)*4;suffix='-I'+str(LEVELS.index(public)+1)+str(LEVELS.index(private)+1)
    s['id']=base['id']+suffix;s['source'].update(profile='DRAMA_INFO',batch='information',base_id=base['id'],public_level=public if not mixed else mixed,private_level=private if not mixed else mixed,public_by_stage=list(public_seq),private_by_stage=list(private_seq),public_menu_mode='at_dish')
    s['rules']['preference_clarity']=public if not mixed else 'mixed'
    # Nested public subsets across variants: same shuffle regardless of levels.
    for d in s['dishes']:
        eat=set(d['eaters']);yes=sorted(eat);no=sorted(set(G)-eat);r.shuffle(yes);r.shuffle(no);ny,nn=PUBLIC[public_seq[d['stage']-1]];nn=min(nn,max(1,N-5)) # at six guests don't make all four edibles known through dislikes
        y=set(yes[:ny]);n=set(no[:nn]);pref={'love':sorted(y),'dislike':sorted(n),'neutral':sorted(set(G)-y-n)};d['public_preferences']=pref
        for g in s['guests']:g['preferences'][d['food_id']]=next(k for k,v in pref.items() if g['id'] in v)
    # Publicly reveal one or two additional visual categories only when not needed by earlier letters.
    # This affects visual overload/atmosphere, not the logical timing of the existing role hints.
    candidates=[];at_reveal=1+L[0]
    for f in ('hat','emblem','jewel','item','banner'):
        if f==s['source']['twist_field']:continue
        if any(c['field']==f and c['snapshot_before_dish']<at_reveal for m in s['messages'] for c in m['conditions']):continue
        if any(c['field']==f for e in s['public_events'] if e['before_dish']<at_reveal for c in e['changes']):continue
        candidates.append(f)
    r.shuffle(candidates);hidden=candidates[:{'sparse':2,'medium':1,'rich':0}[public_seq[0]]]
    for f in hidden:
        ch=[]
        for g in s['guests']:
            val=g['public_initial'].pop(f);g['hidden_initial'][f]=val;ch.append(dict(guest_id=g['id'],field=f,value=val))
        text={'hat':'После приветствия гости снимают дорожные покрывала; теперь видны головные уборы.','emblem':'Служители отодвигают ширмы. Теперь видны эмблемы гостей.','jewel':'При свете новых фонарей становятся различимы украшения гостей.','item':'Гости достают личные вещи, до сих пор оставленные в ларцах.','banner':'Распорядитель открывает до сих пор закрытые полотнища.'}[f]
        s['public_events'].append(dict(id='INFO-'+f,before_dish=at_reveal,text=text+' **'+ '; '.join(names[c['guest_id']]+' '+desc(f,c['value']) for c in ch)+'.**',changes=ch))
    s['public_events'].sort(key=lambda e:(e['before_dish'],e['id']));s['source']['delayed_public_fields']=hidden
    # Remove old food claims from prose and metadata. Retain all actual role hints and all letters.
    for m in s['messages']:
        parts=m['text'].split('\n\n');parts=[p for p in parts if not any(p.startswith(x+' ') for x in FOOD_START)];m['text']='\n\n'.join(parts);m['dish_facts']=[]
    # Same number of useful extra facts per player at each auction. Only neutral guests, never repeated.
    for i,d in enumerate(s['dishes'],1):
        pref=d['public_preferences'];pool=pref['neutral'];remaining=len(set(d['eaters'])-set(pref['love']));unknown=len(pool)
        # if public already determines the whole group there is no extra private fact available.
        if remaining==0 or remaining==unknown: continue
        q={'sparse':int(i in starts or i==max(2,tw-1)),'medium':int(i in starts or i in (tw,max(2,tw-1)) or i%2==0),'rich':1+(i%2==0)}[private_seq[d['stage']-1]]
        q=min(q,max(0,unknown-1))
        # Same YES/NO count for every player, identities vary. Stop once the whole group is inferable.
        types=[True]*remaining+[False]*(unknown-remaining);r2=random.Random(seed+3500*i);r2.shuffle(types);take=[];ny=nn=0
        for val in types:
            if len(take)>=q or ny==remaining or nn==unknown-remaining:break
            take.append(val);ny+=val;nn+=not val
        for o in s['orders']:
            pr=random.Random(seed+1009*i+31*int(o['id'][1:]));yp=sorted(set(pool)&set(d['eaters']));npool=sorted(set(pool)-set(d['eaters']));pr.shuffle(yp);pr.shuffle(npool);chosen=[(yp if val else npool).pop() for val in take]
            own=next(m for m in s['messages'] if m['id']==o['id']+f'-L{i:02}')
            # deliver one meaningful fact via the existing misdelivered letter when possible.
            foreign=next((m for m in s['messages'] if m['actual_recipient']==o['id'] and m['order_id']!=o['id'] and m['before_dish']==i),None)
            for j,g in enumerate(chosen):
                target=foreign if foreign is not None and j==0 else own
                t,f=food(d,g,names,pr);target['text']+='\n\n'+t;target['dish_facts'].append(f)
    for m in s['messages']:
        if not m['conditions'] and not m['dish_facts']:
            # In low-private-information profiles the spare correspondence is explicitly atmosphere, not fake clues.
            at=m['before_dish'];pr=random.Random(seed+at*317+int(m['order_id'][1:]));m['text']+='\n\n'+pr.choice(PAUSE)
            # Existing validators expect bold text only for useful messages; do not bold atmosphere.
    return s

def check(s,base,schema=None):
    if schema is not None:jsonschema.validate(s,schema)
    assert s['orders']==base['orders'];assert [d['eaters'] for d in s['dishes']]==[d['eaters'] for d in base['dishes']]
    assert [m['conditions'] for m in s['messages']]==[m['conditions'] for m in base['messages']]
    G={g['id'] for g in s['guests']};pub=snapshot(s);orig=snapshot(base);p=s['player_count'];D=len(s['dishes']);counts=[];pub_unc=[];priv_unc=[];exactpub=exactpriv=0;fresh=0;maxgap=0
    # Check all references visible by the time their snapshot is used and identical to source.
    for m in s['messages']:
        assert m['text'].count('**')%2==0
        for c in m['conditions']:
            if c['field']!='id':
                at=c['snapshot_before_dish'];assert all(pub[at][g][c['field']]==orig[at][g][c['field']] for g in G)
        for f in m['dish_facts']:
            d=next(d for d in s['dishes'] if d['id']==f['dish_id']);assert d['index']==m['before_dish'];assert (f['guest_id'] in d['eaters'])==f['eats'];assert f['guest_id'] in d['public_preferences']['neutral']
    for d in s['dishes']:
        y=set(d['public_preferences']['love']);n=set(d['public_preferences']['dislike']);u=set(d['public_preferences']['neutral']);assert y<=set(d['eaters']) and not n&set(d['eaters']);assert y|n|u==G and len(y)+len(n)+len(u)==len(G)
        combinations=math.comb(len(u),4-len(y));pub_unc.append(math.log2(combinations));exactpub+=combinations==1;values=[];ct=[]
        for o in s['orders']:
            fs=[f for m in s['messages'] if m['actual_recipient']==o['id'] and m['before_dish']<=d['index'] for f in m['dish_facts'] if f['dish_id']==d['id']];Y=y|{f['guest_id'] for f in fs if f['eats']};NN=n|{f['guest_id'] for f in fs if not f['eats']};C=math.comb(len(G-Y-NN),4-len(Y));assert C>=1;values.append(math.log2(C));ct.append(len(fs));exactpriv+=C==1;fresh+=len(fs)
        assert len(set(ct))==1;assert max(values)-min(values)<1e-9;maxgap=max(maxgap,max(values)-min(values));priv_unc.extend(values)
    return dict(id=s['id'],players=p,public=s['source']['public_level'],private=s['source']['private_level'],dishes=D,pub_entropy=float(np.mean(pub_unc)),private_entropy=float(np.mean(priv_unc)),exact_public=exactpub,exact_private=exactpriv,facts=fresh,max_gap=maxgap,hidden=len(s['source']['delayed_public_fields']))

if __name__=='__main__':
    pa=argparse.ArgumentParser();pa.add_argument('--per-cell',type=int,default=2);pa.add_argument('--save-all',action='store_true');pa.add_argument('--mixed',action='store_true');args=pa.parse_args();cat=json.loads((R/'drama_catalog.json').read_text());sc=schema_for();records=[];catalog=[]
    for e in cat:
        base=json.loads((R/e['path']).read_text());i=int(base['id'].split('-')[-1]);
        if i>args.per_cell:continue
        combos=[(None,None,mixed) for mixed in MIXED] if args.mixed else [(public,private,None) for public,private in itertools.product(LEVELS,repeat=2)]
        for public,private,mixed in combos:
            s=variant(base,public,private,mixed);rec=check(s,base,sc);records.append(rec);path=R/'information_playtest'/(s['id']+'.json')
            if args.mixed or args.save_all or (public,private) in [('sparse','rich'),('medium','medium'),('rich','sparse')]:
                dump(path,s);catalog.append(dict(e,id=s['id'],path='information_playtest/'+path.name,batch='information',public_level=s['source']['public_level'],private_level=s['source']['private_level']))
    dump(R/('mixed_information_catalog.json' if args.mixed else 'information_catalog.json'),catalog);dump(R/'tests'/('mixed_information_validation.json' if args.mixed else 'information_validation.json'),records);print('variants tested',len(records),'saved',len(catalog),flush=True)
