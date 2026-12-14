"""Offline deterministic builder; common seed/roles across profiles for comparison."""
import copy,json,random,itertools,collections,sys
from pathlib import Path
from generate import generate,write,ROOT
from build_letters import enrich
from test_visual import sample,infer,G
from content import FOODS,EVENT_END,EXTRA_EAT,FOREIGN
from extra_templates import EAT_FACTS
PROFILES={'3333':([3,3,3,3],[3,4,4,5]),'4332':([4,3,3,2],[6,4,4,2]),'4422':([4,4,2,2],[6,6,2,2]),'5322':([5,3,2,2],[7,5,2,2])}
POLICIES={'carry':(0,35,None),'reset':(0,35,0),'front':(20,30,None)}
LORE={'carry':'Серебро выдаётся на каждую перемену. Остаток можешь сохранить, но не забывай: тот, кто весь вечер стоит в стороне от торговли, вызывает вопросы. К концу пира останется мало возможностей.','reset':'Серебро выдаётся на эту перемену. Неиспользованное вернёшь перед следующей. Тот, кто стоит в стороне от торговли, вызывает вопросы.','front':'Серебро выдаётся перед каждой переменой. Остаток можешь сохранить. Не стой весь вечер в стороне: это вызывает вопросы.'}
def starts(lengths):return [1+sum(lengths[:i]) for i in range(4)]
def arrangement(base,lengths,r):
    # preserve all 12 distinct groups and exact overall exposure; optimize per-stage spread
    if lengths==[3]*4:return list(range(12))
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
    result=search(list(range(12)),0)
    if result is None:raise ValueError('no balanced arrangement')
    return result

def build(s,i,profile='4332',policy='carry'):
    lengths,slots=PROFILES[profile]; st=starts(lengths);r=random.Random(72103+s['seed']*11+int(profile));b=generate(s,i);old=copy.deepcopy(b); names={g['id']:g['name'] for g in b['guests']}
    ix=arrangement(old['dishes'],lengths,r); b['dishes']=[]; k=0
    for stage,(l,places) in enumerate(zip(lengths,slots),1):
        doubles=set(r.sample(range(l),places-l));clear=r.randrange(l)
        for j in range(l):
            d=copy.deepcopy(old['dishes'][ix[k]]);k+=1; d.update(id=f'D{k:02}',index=k,stage=stage,auction_slots=1+int(j in doubles)); eat=set(d['eaters']);loves=sorted(r.sample(sorted(eat),2));dislikes=sorted(set(G)-eat) if j==clear else [];neutral=sorted(set(G)-set(loves)-set(dislikes));d['public_preferences']={'love':loves,'neutral':neutral,'dislike':dislikes};b['dishes'].append(d)
            for g in b['guests']:g['preferences'][d['food_id']]=next(key for key,val in d['public_preferences'].items() if g['id'] in val)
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
    initial,income,cap=POLICIES[policy];b['rules'].update(starting_money=initial,stage_income=income,budget_policy=policy,carry_limit=cap,tiebreak='final_stage_unspent',stage_lengths=lengths,stage_slots=slots)
    b['id']=f'{b["player_count"]}-{profile}-{policy[0].upper()}-{i+1:03}';b['schema_version']='0.3.1';return b

def source_data(fresh=0):
    raw=json.loads((ROOT/'source/scenarios_with_letters.json').read_text()); data=[enrich(s,i) for i,s in enumerate(raw)]
    data += [enrich(sample(21000+i,2+i%5,4+(i//30)%2),i+len(raw)) for i in range(fresh)]
    return data

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--profile',choices=PROFILES,default='4332');p.add_argument('--policy',choices=POLICIES,default='carry');p.add_argument('--fresh',type=int,default=60);p.add_argument('--output',default='scenarios');a=p.parse_args();out=ROOT/a.output;out.mkdir(exist_ok=True);cat=[]
    for i,s in enumerate(source_data(a.fresh)):
        b=build(s,i,a.profile,a.policy);write(out/f'{b["id"]}.json',b);cat.append({'id':b['id'],'title':b['title'],'player_count':b['player_count'],'path':f'{a.output}/{b["id"]}.json','schema_version':b['schema_version']})
    write(ROOT/('catalog.json' if a.output=='scenarios' else f'catalog_{a.output}.json'),cat); print('generated',len(cat),a.profile,a.policy)
if __name__=='__main__':main()
