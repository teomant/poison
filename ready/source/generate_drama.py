"""v0.4 experimental deterministic scenario generator; no runtime LLM.
Usage: python ready/source/generate_drama.py --per-curve 6 --seed 40400
"""
import random, json, itertools as it, copy, collections, argparse, math
from pathlib import Path
import numpy as np
import jsonschema
from content import FOODS,TITLES as GUEST_TITLES
from drama_content import *
R=Path(__file__).resolve().parents[1]
ROLES=('patron','main','side1','side2','ally')
PROFILES={2:(6,[3,2,2,1],[[2,1,1],[2,1],[1,1],[1]]),3:(6,[3,3,2,2],[[2,2,1],[2,2,1],[1,1],[1,1]]),**{p:(8,[4,4,2,2],[[2]*4,[2]*4,[1,1],[1,1]]) for p in (4,5,6)}}
FIELDS={'robe':['красный','синий','зелёный','белый','чёрный'],'hat':['высокая шапка','круглая шапка','корона','без головного убора'],'emblem':['дракон','журавль','тигр','лотос'],'jewel':['брошь','браслет','ожерелье','без украшения'],'item':['веер','свиток','чаша','без предмета'],'banner':['золотое','серебряное','пурпурное','чёрное']}
CURVES=['gradual','early_minor','early_main','late_burst']
THRESHOLDS=(1,2)

def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def schedule(L,curve,r):
    s2=1+L[0];s3=1+sum(L[:2]);s4=1+sum(L[:3]);n=sum(L)
    if curve=='early_minor':tw=s2; targets=(3,);main=s3;minor=tw
    elif curve=='early_main':tw=s2+r.randrange(max(1,L[1]-1));targets=(1,);main=tw;minor=s3
    elif curve=='late_burst':tw=s3;targets=(1,3);main=minor=tw
    else:tw=s3;targets=(1,);main=tw;minor=s2+L[1]-1
    return dict(twist=tw,targets=targets,main=main,minor=minor,patron=(min(s4,s3+1) if curve=='early_minor' else s4),pair_at=max(2,min(tw-1,minor-1,main-1)),forecast=max(1,tw-2))

def orders(G,p,r):
    for _ in range(10000):
        patrons=r.sample(G,p);mains=r.sample(G,p)
        if any(a==b for a,b in zip(patrons,mains)):continue
        arr=[dict(zip(ROLES,[a,b]+r.sample([g for g in G if g not in (a,b)],3))) for a,b in zip(patrons,mains)]
        A=[{o[k] for k in ('main','side1','side2')} for o in arr];B=[{o[k] for k in ('patron','ally')} for o in arr]
        if all(any(A[i]&A[j] or B[i]&B[j] for j in range(p) if j!=i) and any(A[i]&B[j] or B[i]&A[j] for j in range(p) if j!=i) for i in range(p)):return arr
    raise RuntimeError('orders')
def menu(G,L,oo,r):
    for _ in range(2000):
        total=collections.Counter();ds=[]
        for l in L:
            local=collections.Counter()
            for _ in range(l):
                d=tuple(sorted(sorted(G,key=lambda g:local[g]*100+total[g]+r.random()*1.5)[:4]));ds.append(d);local.update(d);total.update(d)
        if max(total.values())-min(total.values())>1 or len(set(ds))<len(ds)-1:continue
        if not all(any((o['patron'] in d)!=(o['main'] in d) for d in ds[sum(L[:2]):]) for o in oo):continue
        # Every role appears and has at least one differentiating dish against the patron.
        if not all(any((o[k] in d)!=(o['patron'] in d) for d in ds) for o in oo for k in ('main','side1','side2','ally')):continue
        return ds
    raise RuntimeError('menu')

def snapshot(s):
    now={g['id']:dict(g['public_initial']) for g in s['guests']};out={}
    for d in s['dishes']:
        for e in s['public_events']:
            if e['before_dish']==d['index']:
                for c in e['changes']:now[c['guest_id']][c['field']]=c['value']
        out[d['index']]=copy.deepcopy(now)
    return out

def cond(role,field,op,value,at):return dict(role=role,field=field,op=op,value=str(value),snapshot_before_dish=at)
def desc(field,v,neg=False):
    if field=='robe':return ('не одет в ' if neg else 'одет в ')+{'красный':'красное','синий':'синее','зелёный':'зелёное','белый':'белое','чёрный':'чёрное'}[v]
    if field=='banner':return ('не находится под ' if neg else 'находится под ')+{'золотое':'золотым','серебряное':'серебряным','пурпурное':'пурпурным','чёрное':'чёрным'}[v]+' знаменем'
    if field=='item':
        if v=='без предмета':return 'держит предмет в руках' if neg else 'ничего не держит в руках'
        return ('не держит ' if neg else 'держит ')+{'веер':'веер','свиток':'свиток','чаша':'чашу'}[v]
    if field=='hat':
        if v=='без головного убора':return 'носит головной убор' if neg else 'сидит с непокрытой головой'
        return ('не носит ' if neg else 'носит ')+{'высокая шапка':'высокую шапку','круглая шапка':'круглую шапку','корона':'корону'}[v]
    if field=='jewel':
        if v=='без украшения':return 'носит украшение' if neg else 'не носит украшений'
        return ('не носит ' if neg else 'носит ')+{'брошь':'брошь','браслет':'браслет','ожерелье':'ожерелье'}[v]
    if field=='emblem':return ('не отмечен знаком ' if neg else 'отмечен знаком ')+{'дракон':'дракона','журавль':'журавля','тигр':'тигра','лотос':'лотоса'}[v]
    if field=='seat':return ('не занимает ' if neg else 'занимает ')+f'место №{v}'
    raise ValueError(field)
def future_desc(field,v):
    if field=='robe':return 'будет одет в '+{'красный':'красное','синий':'синее','зелёный':'зелёное','белый':'белое','чёрный':'чёрное'}[v]
    if field=='banner':return 'окажется под '+{'золотое':'золотым','серебряное':'серебряным','пурпурное':'пурпурным','чёрное':'чёрным'}[v]+' знаменем'
    if field=='item':return 'останется с пустыми руками' if v=='без предмета' else 'будет держать '+{'веер':'веер','свиток':'свиток','чаша':'чашу'}[v]
    if field=='seat':return f'будет сидеть на месте №{v}'
    raise ValueError(field)
def clause(role,before,after,pub,names,at,r):
    if before==after:return None,[]
    pre=r.choice(ROLE_INTRO[role])
    if len(after)==1:
        name=names[next(iter(after))];txt=f'**Я — {name}.**' if role=='patron' else f'**{ROLE[role]} — {name}.**'
        return pre+' '+txt,[cond(role,'id','eq',next(iter(after)),at)]
    # One visible fact preferred, no compound ambiguous natural-language rules.
    opts=[]
    for field in FIELDS:
        for v in sorted(set(pub[g][field] for g in before)):
            for op in ('eq','ne'):
                if {g for g in before if (pub[g][field]==v)==(op=='eq')}==after:opts.append((field,op,v))
    if opts:
        f,op,v=r.choice(opts);phrase=desc(f,v,op=='ne');return pre+f' **{ROLE[role]} — тот, кто {phrase}.**',[cond(role,f,op,v,at)]
    removed=sorted(before-after); kept=', '.join(names[g] for g in sorted(after))
    if len(removed)<len(after):
        excluded=' и не '.join(names[g] for g in removed); line=f'**Меня не ищи среди этих гостей: {", ".join(names[g] for g in removed)}.**' if role=='patron' else f'**{ROLE[role]} — не {excluded}.**'
    else:line=f'**Меня ищи среди этих гостей: {kept}.**' if role=='patron' else f'**{ROLE[role]} — кто-то из этих гостей: {kept}.**'
    return pre+' '+line,[cond(role,'id','ne',g,at) for g in removed]

def food(d,g,names,r):
    eats=g in d['eaters'];t=r.choice(FOOD_YES if eats else FOOD_NO).format(name=names[g],dish=d['name']);return r.choice(FOOD_START)+' **'+t+'**',dict(dish_id=d['id'],guest_id=g,eats=eats)

def make_event(G,initial,oo,spares,sch,field,r):
    # Future trait partitions the pair of candidates for each relevant role; nobody's future trait is public until the event.
    edges=[]
    for o in oo:
        for k in sch['targets']:
            partner={1:2,3:4}[k];edges.append((o[ROLES[k]],o[ROLES[partner]]))
    required={a for a,b in edges}
    local=r.random()<.6 and len(required)<len(G)-1
    if local:
        count=min(len(G),max(2,len(required)+r.randrange(0,2)));affected=sorted(required|set(r.sample([g for g in G if g not in required],count-len(required))))
    else:affected=G
    for _ in range(2000):
        new={g:initial[g][field] for g in G}
        if field=='seat':
            vals=[initial[g][field] for g in affected];r.shuffle(vals);new.update(zip(affected,vals))
            if any(new[g]==initial[g][field] for g in affected):continue
        else:new.update({g:r.choice([v for v in FIELDS[field] if v!=initial[g][field]]) for g in affected})
        if all(new[a]!=new[b] for a,b in edges):break
    else:raise RuntimeError('event colouring')
    changes=[dict(guest_id=g,field=field,value=new[g]) for g in affected]
    return new,changes

def generate(p,curve,i,seed):
    N,L,slots=PROFILES[p];G=list('ABCDEFGH'[:N]);r=random.Random(seed);n=sum(L);sch=schedule(L,curve,r);oo=orders(G,p,r);ds=menu(G,L,oo,r);names=dict(zip(G,r.sample(NAMES,N)));titles=dict(zip(G,r.sample(GUEST_TITLES,N)));seats=r.sample(list(range(1,N+1)),N)
    guests=[dict(id=g,name=names[g],title=titles[g],portrait_key=chr(97+j),public_initial={'seat':seats[j],**{f:r.choice(vals) for f,vals in FIELDS.items()}},hidden_initial={},preferences={}) for j,g in enumerate(G)]
    initial={g['id']:g['public_initial'] for g in guests};spares=[r.sample([g for g in G if g not in o.values()],N-5) for o in oo];field=r.choice(list(EVENT_CHANGE));new,changes=make_event(G,initial,oo,spares,sch,field,r)
    title=r.choice(TITLES[curve]);sid=f'DR-{p}-{CURVES.index(curve)+1}-{i+1:03}'
    affected=[c['guest_id'] for c in changes]
    if field=='seat':event_details='; '.join(f'{names[g]} — место №{new[g]}' for g in affected)
    else:event_details='; '.join(f'{names[g]} {desc(field,new[g])}' for g in affected)
    events=[dict(id='E1',before_dish=1,text=r.choice(EVENT_OPEN),changes=[]),dict(id='E2',before_dish=sch['twist'],text=r.choice((EVENT_LOCAL if len(affected)<N else EVENT_CHANGE)[field])+' **'+event_details+'.**',changes=changes)]
    # A second visible change unrelated to contracts: no new direct role condition, helps vary the scene.
    other=next(f for f in ('seat','item','banner','robe') if f!=field);at=next((x for x in [1+L[0],1+sum(L[:2]),2] if x!=sch['twist']),2);a,b=r.sample(G,2);v1,v2=initial[a][other],initial[b][other]
    if other=='seat':events.append(dict(id='E3',before_dish=at,text=f'После короткого перерыва **{names[a]} и {names[b]} меняются местами**.',changes=[dict(guest_id=a,field=other,value=v2),dict(guest_id=b,field=other,value=v1)]))
    else:events.append(dict(id='E3',before_dish=at,text=r.choice(EVENT_PAUSE),changes=[]))
    events.append(dict(id='E4',before_dish=1+sum(L[:3]),text=f'Гонг возвещает последнюю часть вечера. **Осталось подач: {L[-1]}.**',changes=[]));events.sort(key=lambda e:(e['before_dish'],e['id']))
    sig=r.sample(SEALS,p);ords=[dict(id=f'P{j+1}',signature=sig[j],roles=o,motivation=r.choice(MOTIVE).format(**{k:names[v] for k,v in o.items()})) for j,o in enumerate(oo)]
    foods=[dict(id=f'F{j+1:02}',name=f) for j,f in enumerate(r.sample(FOODS,n+4))];dishes=[]
    for stage,sl in enumerate(slots,1):
        for j,k in enumerate(sl):
            ix=len(dishes);f=foods[ix];eat=set(ds[ix]);love=set(r.sample(sorted(eat),2));dis=set(r.sample(sorted(set(G)-eat),1 if N==6 else r.choice([1,2])));pref=dict(love=sorted(love),dislike=sorted(dis),neutral=sorted(set(G)-love-dis));dishes.append(dict(id=f'D{ix+1:02}',index=ix+1,stage=stage,auction_slots=k,exclusive_allowed=k==2,food_id=f['id'],name=f['name'],eaters=sorted(eat),public_preferences=pref))
            for g in guests:g['preferences'][f['id']]=next(a for a,v in pref.items() if g['id'] in v)
    for f in foods[n:]:
        a=r.sample(G,N)
        for g in guests:g['preferences'][f['id']]='love' if g['id'] in a[:2] else 'dislike' if g['id'] in a[2:4] else 'neutral'
    s=dict(schema_version='0.4.0',id=sid,title=title,player_count=p,guest_count=N,stage_count=4,rules=dict(starting_money=0,stage_income=35,budget_policy='carry',carry_limit=None,tiebreak='unspent',death_threshold=2,hurt_threshold=1,effects=[-1,0,1],score=dict(main=[0,2,5],side1=[0,1,2],side2=[0,1,2],ally=[2,1,0]),stage_lengths=L,stage_slots=list(map(sum,slots)),exclusive_rule='two_separate_bids_one_effect',preference_clarity='clear',known_eater_count=4,letter_schedule='dramatic_v040'),features=list(FIELDS),guests=guests,food_catalog=foods,dishes=dishes,public_events=events,orders=ords,messages=[],timeline=[dict(type='briefing')]+[dict(type=t,dish_id=d['id']) for d in dishes for t in ('before','after')]+[dict(type='final')],source=dict(profile='DRAMA',batch='drama',seed=seed,curve=curve,twist_field=field,twist_before_dish=sch['twist'],schedule=sch))
    pubs=snapshot(s)
    def add(o,actual,at,tag,body,cs=(),fs=()):s['messages'].append(dict(id=o['id']+'-'+tag,before_dish=at,signature=o['signature'],order_id=o['id'],intended_recipient=o['id'],actual_recipient=actual,text='\n\n'.join(body),conditions=list(cs),dish_facts=list(fs)))
    for j,o in enumerate(ords):
        rr=o['roles'];sp=spares[j];pairs=[{rr['patron'],sp[0]},{rr['main'],rr['side1']},{rr['side2'],rr['ally']}];ix=(0,1,1,2,2);direction=r.choice([1,-1]);broad=[pairs[k]|pairs[(k+direction)%3]|set(sp[1:]) for k in ix];pair=[pairs[k] for k in ix];masks=[set(G) for _ in ROLES];used=set();own_fact={1,1+L[0],1+sum(L[:2]),1+sum(L[:3]),sch['twist']}
        for at,d in enumerate(dishes,1):
            stage=d['stage'];openings=[x for x in OPEN[stage-1] if x not in used];intro=r.choice(openings or OPEN[stage-1]);used.add(intro);body=[intro]+([ARC[curve]] if at==1 else []);cs=[];fs=[]
            desired={}
            if at==1:desired.update({k:broad[k] for k in (0,1)})
            if at==2:desired.update({k:broad[k] for k in (2,3,4)})
            if at==max(2,sch['pair_at']-1):desired.update({k:pair[k] for k in (0,1)})
            if at==sch['pair_at']:desired.update({k:pair[k] for k in (2,3,4)})
            for when,indices in [(sch['main'],(1,2)),(sch['minor'],(3,4)),(sch['patron'],(0,))]:
                if at==when:
                    for k in indices:
                        # Event solves one role; its counterpart follows from distinctness.
                        if k in sch['targets'] or (k in (2,4) and k-1 in sch['targets']):continue
                        desired[k]={rr[ROLES[k]]}
            for k,target in sorted(desired.items()):
                target=set(target)&masks[k];t,c=clause(ROLES[k],masks[k],target,pubs[at],names,at,r)
                if t:body.append(t);cs+=c;masks[k]=target
            # Time-indexed preannounced clue: evaluated only when its snapshot becomes public.
            if at==sch['forecast']:
                for k in sch['targets']:
                    role=ROLES[k];v=new[rr[role]];body.append(r.choice(ROLE_INTRO[role])+' '+r.choice(FORECAST_LEAD[field])+f' **Перед подачей №{sch["twist"]} {ROLE[role].lower()} {future_desc(field,v)}.**');cs.append(cond(role,field,'eq',v,sch['twist']))
            if at in own_fact:
                neutral=d['public_preferences']['neutral'];pool=[g for g in neutral if (g in d['eaters'])==(at%2==1)];g=r.choice(pool or neutral);t,f=food(d,g,names,r);body.append(t);fs.append(f)
            if at==1:body.append('Серебро можешь оставить до следующей перемены. Но при дворе замечают и тех, кто весь вечер молчит.')
            if len(body)==1:
                # Dish-specific message instead of empty flavour. Public fact is a reminder, not extra private knowledge.
                g=r.choice(d['public_preferences']['love']+d['public_preferences']['dislike']);t,f=food(d,g,names,r);body.append(t);fs.append(f)
            add(o,o['id'],at,f'L{at:02}',body,cs,fs)
            if at==min(n,sch['twist']+1):
                # Confirm the inference only after the event; the previous letter was the actual clue.
                confirmed=[q for k in sch['targets'] for q in (k,k+1)];claims=[f'**{ROLE[ROLES[q]]} — {names[rr[ROLES[q]]]}.**' for q in confirmed];add(o,o['id'],at,'CONF',['Ты видел перемену в зале. Теперь можно сказать прямо: '+' '.join(claims)],[cond(ROLES[q],'id','eq',rr[ROLES[q]],at) for q in confirmed])
        # Foreign letters are distributed only after all own letters exist (avoid duplicate knowledge).
    for j,o in enumerate(ords):
        at=max(2,sch['twist']-1);d=dishes[at-1];recipient=ords[(j+1)%p]['id'];known={f['guest_id'] for m in s['messages'] if m['actual_recipient']==recipient for f in m['dish_facts'] if f['dish_id']==d['id']};pool=[g for g in d['public_preferences']['neutral'] if g in d['eaters'] and g not in known];g=r.choice(pool);t,f=food(d,g,names,r);add(o,recipient,at,'X',[r.choice(FOREIGN),t],fs=[f])
    s['messages'].sort(key=lambda m:(m['before_dish'],m['id']));return s

if __name__=='__main__':
    from validate_drama import validate, schema_for
    pa=argparse.ArgumentParser();pa.add_argument('--per-curve',type=int,default=10);pa.add_argument('--seed',type=int,default=40400);args=pa.parse_args();schema=schema_for();dump(R/'scenario.schema.json',schema);cat=[];report=[]
    for p in PROFILES:
        for curve in CURVES:
            for i in range(args.per_curve):
                for retry in range(100):
                    try:
                        s=generate(p,curve,i,args.seed+p*100000+CURVES.index(curve)*10000+i*100+retry);rec=validate(s,schema);break
                    except (AssertionError,RuntimeError,ValueError) as e:
                        if retry==99:raise RuntimeError((p,curve,i,str(e))) from e
                path=R/'drama_playtest'/(s['id']+'.json');dump(path,s);cat.append(dict(id=s['id'],title=s['title'],player_count=p,guest_count=s['guest_count'],path='drama_playtest/'+path.name,schema_version=s['schema_version'],batch='drama',seed=s['source']['seed'],stage_lengths=s['rules']['stage_lengths'],stage_slots=s['rules']['stage_slots'],budget_policy='carry',exclusive_rule=s['rules']['exclusive_rule']));report.append(rec)
            print(p,curve,args.per_curve,'OK',flush=True)
    dump(R/'drama_catalog.json',cat);dump(R/'tests'/'drama_validation.json',report)
