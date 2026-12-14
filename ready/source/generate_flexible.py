"""Offline deterministic builder; common seed/roles across profiles for comparison."""
import copy,json,random,itertools,collections,sys
from pathlib import Path
from generate import generate,write,ROOT
from build_letters import enrich
from test_visual import sample,infer,G
from content import FOODS,EVENT_END,EXTRA_EAT,FOREIGN
from extra_templates import EAT_FACTS
EAT_FACTS=EAT_FACTS+['Слуги уже знают, кому подать «{dish}». Запомни: {name} {verb} это блюдо.','На эту перемену запомни одно: {name} {verb} «{dish}».','Вести из зала недвусмысленны: {name} {verb} блюдо «{dish}».','Не упусти ещё одну подробность: {name} {verb} «{dish}».']
PROFILES={'3222':([3,2,2,2],[4,3,2,2]),'4332':([4,3,3,2],[6,4,4,2]),'5433':([5,4,3,3],[7,6,4,3]),'3333':([3,3,3,3],[4,4,4,4]),'4422':([4,4,2,2],[6,6,2,2]),'5322':([5,3,2,2],[7,5,2,2]),'4322':([4,3,2,2],[6,4,2,2]),'4332S':([4,3,3,2],[4,3,3,2]),'4332D':([4,3,3,2],[8,6,6,4]),'4332W':([4,3,3,2],[9,6,4,2]),'4332L':([4,3,3,2],[4,4,4,4]),'3222W':([3,2,2,2],[6,4,3,2]),'5433S':([5,4,3,3],[5,4,3,3]),'4422H':([4,4,2,2],[8,8,2,2]),'4332H':([4,3,3,2],[8,6,4,2]),'5433H':([5,4,3,3],[9,7,3,3]),'4422M':([4,4,2,2],[7,7,2,2]),'4422T':([4,4,2,2],[7,6,3,2]),'4322M':([4,3,2,2],[7,5,2,2])}
POLICIES={'carry':(0,35,None),'reset':(0,35,0),'front':(20,30,None)}
LORE={'carry':'Серебро выдаётся на каждую перемену. Остаток можешь сохранить, но не забывай: тот, кто весь вечер стоит в стороне от торговли, вызывает вопросы. К концу пира останется мало возможностей.','reset':'Серебро выдаётся на эту перемену. Неиспользованное вернёшь перед следующей. Тот, кто стоит в стороне от торговли, вызывает вопросы.','front':'Серебро выдаётся перед каждой переменой. Остаток можешь сохранить. Не стой весь вечер в стороне: это вызывает вопросы.'}
POLICIES['cap15']=(0,35,15)
LORE['cap15']='Серебро выдаётся перед каждой переменой. До пятнадцати монет можешь отложить, остальное вернёшь: долго стоять в стороне от торговли подозрительно.'
def starts(lengths):return [1+sum(lengths[:i]) for i in range(4)]
def arrangement(base,lengths,r):
    # Select balanced sets of four diners from disjoint omitted pairs.
    ring=list(G);r.shuffle(ring);matches=[]
    for _ in range(5):
        matches.append([tuple(sorted((ring[j],ring[5-j]))) for j in range(3)]);ring=[ring[0],ring[-1],*ring[1:-1]]
    r.shuffle(matches);pairs=sum(matches,[])[:sum(lengths)]
    base=[{'eaters':sorted(set(G)-set(p))} for p in pairs]
    def search(pool,stage):
        if stage==4:return [] if not pool else None
        l=lengths[stage]; options=list(itertools.combinations(pool,l));r.shuffle(options)
        for group in options:
            count=collections.Counter(g for j in group for g in base[j]['eaters'])
            if max(count[g] for g in G)-min(count[g] for g in G)>1:continue
            rest=search([j for j in pool if j not in group],stage+1)
            if rest is not None:
                group=list(group);r.shuffle(group);return group+rest
        return None
    result=search(list(range(sum(lengths))),0)
    if result is None:raise ValueError('no balanced arrangement')
    return [base[j]['eaters'] for j in result]

def build(s,i,profile='4332',policy='carry',clarity='clear',exclusive=True,scale=False):
    lengths,slots=PROFILES[profile]; st=starts(lengths);r=random.Random(72103+s['seed']*11+sum(map(ord,profile)));b=generate(s,i);old=copy.deepcopy(b); names={g['id']:g['name'] for g in b['guests']}
    if scale:
        p=b['player_count'];slots=[max(l,min(l*min(3,p),v+(1 if p>=5 and j<2 else -max(1,(v-l)//2) if p==2 else 0))) for j,(l,v) in enumerate(zip(lengths,slots))]
    else:slots=[min(l*b['player_count'],v) for l,v in zip(lengths,slots)]
    # arrangement returns indices into its own omitted-pair list; return eater groups instead.
    groups=arrangement(old['dishes'],lengths,r);n=sum(lengths);foods=r.sample(FOODS,n+4);b['food_catalog']=[{'id':f'F{j+1:02}','name':x} for j,x in enumerate(foods)];b['dishes']=[];k=0
    for g in b['guests']:g['preferences']={}
    for stage,(l,places) in enumerate(zip(lengths,slots),1):
        counts=[1]*l
        for _ in range(places-l):counts[r.choice([j for j in range(l) if counts[j]==min(counts)])]+=1
        clear=r.randrange(l)
        for j in range(l):
            eat=set(groups[k]);food=b['food_catalog'][k];k+=1;nl=2;nd=2 if clarity=='exact' or j==clear else 1 if clarity=='clear' else 0
            loves=sorted(r.sample(sorted(eat),nl));dislikes=sorted(r.sample(sorted(set(G)-eat),nd));neutral=sorted(set(G)-set(loves)-set(dislikes));d={'id':f'D{k:02}','index':k,'stage':stage,'auction_slots':counts[j],'exclusive_allowed':exclusive and counts[j]==2,'food_id':food['id'],'name':food['name'],'eaters':sorted(eat),'public_preferences':{'love':loves,'neutral':neutral,'dislike':dislikes}};b['dishes'].append(d)
            for g in b['guests']:g['preferences'][d['food_id']]=next(key for key,val in d['public_preferences'].items() if g['id'] in val)
    for f in b['food_catalog'][n:]:
        a=r.sample(list(G),6)
        for g in b['guests']:g['preferences'][f['id']]='love' if g['id'] in a[:2] else 'dislike' if g['id'] in a[2:4] else 'neutral'
    for e,at in zip(b['public_events'],[1,st[1],st[1]+1,st[2],st[3]]):e['before_dish']=at
    b['public_events'][-1]['text']=f'Удар гонга возвещает заключительную часть пира. До конца осталось подач: {lengths[-1]}.'
    b['messages']=[]
    for j,o in enumerate(b['orders']):
        pid=o['id'];roles=o['roles'];sig=o['signature']
        def add(at,tag,text,conditions=(),facts=(),actual=None):
            cs=[dict(c,snapshot_before_dish=at) for c in conditions]
            b['messages'].append({'id':f'{pid}-{tag}','before_dish':at,'signature':sig,'order_id':pid,'intended_recipient':pid,'actual_recipient':actual or pid,'text':text,'conditions':cs,'dish_facts':list(facts)})
        def fact(at,candidates=None):
            d=b['dishes'][at-1];pool=d['public_preferences']['neutral'];relevant=set(roles.values()) if candidates is None else set(candidates['main'])|set(candidates['patron']);x=r.choice(sorted(set(pool)&relevant) or pool);eats=x in d['eaters'];return r.choice(EAT_FACTS).format(name=names[x],verb='попробует' if eats else 'пропустит',dish=d['name']),{'dish_id':d['id'],'guest_id':x,'eats':eats}
        for q,l in enumerate(s['letters_by_player'][j]):
            at=st[q];body=l['text'].replace(' Больше писем не будет.',''); facts=[]
            # All stage openings get an extra precise current-dish fact, not a new message.
            t,f= fact(at,s['candidate_history'][j][q]);body+='\n\n'+t;facts.append(f)
            if q==0:body+='\n\n'+LORE[policy]
            add(at,f'S{q+1}',body,[x['condition'] for x in l['trace']]+l['redundant_confirmations'],facts)
        for q,at in enumerate([2,st[1]+1]):
            t,f=fact(at);add(at,f'F{q+1}',t,facts=[f])
        at=st[2]+1;target=roles['main'];add(at,'X',r.choice(FOREIGN).format(name=names[target]),[{'role':'main','field':'id','op':'eq','value':target}],actual=f'P{(j+1)%b["player_count"]+1}')
    b['messages'].sort(key=lambda m:(m['before_dish'],m['id']));b['timeline']=[{'type':'briefing'}]+[{'type':t,'dish_id':d['id']} for d in b['dishes'] for t in ('before','after')]+[{'type':'final'}]
    initial,income,cap=POLICIES[policy];b['rules'].update(starting_money=initial,stage_income=income,budget_policy=policy,carry_limit=cap,tiebreak='final_stage_unspent' if policy in ('reset','cap15') else 'unspent',stage_lengths=lengths,stage_slots=slots,exclusive_rule='one_effect' if exclusive else 'none',preference_clarity=clarity,known_eater_count=4)
    b['id']=f'{b["player_count"]}-{profile}-{policy.upper()}-{clarity[0].upper()}-{int(exclusive)}-{i+1:03}'+('-S' if scale else '');b['schema_version']='0.3.2';return b

def source_data(fresh=0):
    raw=json.loads((ROOT/'source/scenarios_with_letters.json').read_text()); data=[enrich(s,i) for i,s in enumerate(raw)]
    data += [enrich(sample(21000+i,2+i%5,4+(i//30)%2),i+len(raw)) for i in range(fresh)]
    return data

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--profile',choices=PROFILES,default='4332');p.add_argument('--policy',choices=POLICIES,default='carry');p.add_argument('--fresh',type=int,default=60);p.add_argument('--output',default='scenarios_flexible');p.add_argument('--clarity',default='clear',choices=['clear','vague','exact']);p.add_argument('--no-exclusive',action='store_true');p.add_argument('--scale',action='store_true');a=p.parse_args();out=ROOT/a.output;out.mkdir(exist_ok=True);cat=[]
    for i,s in enumerate(source_data(a.fresh)):
        b=build(s,i,a.profile,a.policy,a.clarity,not a.no_exclusive,a.scale);write(out/f'{b["id"]}.json',b);cat.append({'id':b['id'],'title':b['title'],'player_count':b['player_count'],'path':f'{a.output}/{b["id"]}.json','schema_version':b['schema_version']})
    write(ROOT/('catalog.json' if a.output=='scenarios' else f'catalog_{a.output}.json'),cat); print('generated',len(cat),a.profile,a.policy)
if __name__=='__main__':main()
