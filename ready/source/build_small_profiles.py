"""Offline small-table profiles. Existing 0.3.4 scenarios remain untouched."""
import collections, itertools as it, json, random, copy
from pathlib import Path
import numpy as np
import jsonschema
from revise_letters_v034 import ROLES, clause, snapshots, INTRO, food_text
from content import FOODS, MOTIVES, EVENT_START, EVENT_MID, EVENT_SEAT
R=Path(__file__).resolve().parents[1]
PROFILES={2:('DUEL',[3,2,2,1],[[2,1,1],[2,1],[1,1],[1]],5,3),3:('TRIO',[3,3,2,2],[[2,2,1],[2,2,1],[1,1],[1,1]],6,4)}

def dump(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def masks_plan(N):
    G=set(range(N)); perms=list(it.permutations(G,5)); pairs=[{0,4},{1,2},{1,2},{3} if N==5 else {3,5},{0,4}]
    def proj(m):
        valid=[p for p in perms if all(p[i] in m[i] for i in range(5))]
        return [set(p[i] for p in valid) for i in range(5)],len(valid)
    for opt in it.product(*[[set(c) for c in it.combinations(G,3) if p<=set(c)] for p in pairs]):
        if proj(opt)[0]==list(opt): break
    else: raise AssertionError('no early mask')
    first=[opt[i] if i<2 else G for i in range(5)]; assert proj(first)[0]==first
    middle=[set(x) for x in pairs]; middle[3]={3}; third=[set(x) for x in middle];third[1]={1};third[2]={2}
    return first,list(opt),pairs,middle,third,[{i} for i in range(5)]

def make_orders(s,G,r):
    old=s['orders']; names={g['id']:g['name'] for g in s['guests']}
    for _ in range(10000):
        roles=[dict(zip(ROLES,r.sample(G,5))) for o in old]
        if len({x['patron'] for x in roles})!=len(old) or len({x['main'] for x in roles})!=len(old):continue
        attacks=[{x[k] for k in ('main','side1','side2')} for x in roles]; protects=[{x[k] for k in ('patron','ally')} for x in roles]
        if not all(any((attacks[i]&attacks[j]) or (protects[i]&protects[j]) for j in range(len(old)) if i!=j) and any((attacks[i]&protects[j]) or (protects[i]&attacks[j]) for j in range(len(old)) if i!=j) for i in range(len(old))):continue
        for o,x in zip(old,roles):o['roles']=x;o['motivation']=r.choice(MOTIVES).format(**{k:names[v] for k,v in x.items()})
        return
    raise RuntimeError('orders')

def make_menu(G,L,K,orders,r):
    n=sum(L); possible=list(it.combinations(G,K)); effects=np.array(list(it.product((-1,0,1),repeat=n)),dtype=np.int8); actions=np.count_nonzero(effects,axis=1); options={}
    for l in set(L):
        options[l]=[]
        for group in it.combinations(possible,l):
            counts=[sum(g in d for d in group) for g in G]
            if max(counts)-min(counts)<=1: options[l].append(group)
    for _ in range(10000):
        stages=[list(r.choice(options[l])) for l in L]; [r.shuffle(x) for x in stages]; menu=sum(stages,[])
        counts=[sum(g in d for d in menu) for g in G]
        if max(counts)-min(counts)>1 or len(set(menu))<n-1:continue
        if any(not any((o['roles']['main'] in d)!=(o['roles']['patron'] in d) for d in menu[sum(L[:2]):]) for o in orders):continue
        A=np.array([[int(g in d) for g in G] for d in menu],dtype=np.int8); total=effects@A; minima=[]
        for o in orders:
            a,b,c,d,e=[G.index(o['roles'][k]) for k in ROLES];good=(total[:,a]<=1)&(total[:,b]>=2)&(total[:,c]>=2)&(total[:,d]>=2)&(total[:,e]<=0)
            if not good.any():break
            minima.append(int(actions[good].min()))
        if len(minima)==len(orders) and max(minima)<=5:return menu,minima
    raise RuntimeError('menu not found')

def generate(s,i):
    p=s['player_count'];name,L,slots,N,K=PROFILES[p];r=random.Random(35000+p*1000+i);s=copy.deepcopy(s);s['id']=f'{name}-{p}-{i+1:02}';s['guest_count']=N;s['schema_version']='0.3.5';s['source'].update(profile=name,batch='small',seed=35000+p*1000+i);s['guests']=s['guests'][:N];G=[g['id'] for g in s['guests']];names={g['id']:g['name'] for g in s['guests']};n=sum(L);st=[1+sum(L[:i]) for i in range(4)]
    for k,g in enumerate(s['guests'],1):g['public_initial']['seat']=k;g['preferences']={}
    make_orders(s,G,r);menu,minima=make_menu(G,L,K,s['orders'],r)
    s['rules'].update(stage_lengths=L,stage_slots=list(map(sum,slots)),known_eater_count=K,letter_schedule='small_v035')
    s['food_catalog']=[dict(id=f'F{j+1:02}',name=f) for j,f in enumerate(r.sample(FOODS,n+4))];s['dishes']=[]
    for stage,sl in enumerate(slots,1):
        for j,seat in enumerate(sl):
            k=len(s['dishes']);f=s['food_catalog'][k];eat=set(menu[k]);love=set(r.sample(sorted(eat),2));dis=set(r.sample(sorted(set(G)-eat),2 if j==len(sl)-1 and len(sl)>1 else 1));pref=dict(love=sorted(love),dislike=sorted(dis),neutral=sorted(set(G)-love-dis));s['dishes'].append(dict(id=f'D{k+1:02}',index=k+1,stage=stage,auction_slots=seat,exclusive_allowed=seat==2,food_id=f['id'],name=f['name'],eaters=sorted(eat),public_preferences=pref))
            for g in s['guests']:g['preferences'][f['id']]=next(a for a,v in pref.items() if g['id'] in v)
    for f in s['food_catalog'][n:]:
        a=r.sample(G,len(G))
        for g in s['guests']:g['preferences'][f['id']]='love' if g['id'] in a[:2] else 'dislike' if g['id'] in a[2:4] else 'neutral'
    a,b=r.sample(G,2);seats={g['id']:g['public_initial']['seat'] for g in s['guests']};s['public_events']=[dict(id='E1',before_dish=1,text=r.choice(EVENT_START),changes=[]),dict(id='E2',before_dish=st[1],text='Служители разворачивают знамёна за местами гостей.',changes=[dict(guest_id=g['id'],field=f,value=v) for g in s['guests'] for f,v in g['hidden_initial'].items()]),dict(id='E3',before_dish=st[1]+1,text=r.choice(EVENT_MID),changes=[]),dict(id='E4',before_dish=st[2],text=r.choice(EVENT_SEAT).format(a=names[a],b=names[b]),changes=[dict(guest_id=a,field='seat',value=seats[b]),dict(guest_id=b,field='seat',value=seats[a])]),dict(id='E5',before_dish=st[3],text=f'Удар гонга возвещает заключительную часть пира. Осталось подач: {L[-1]}.',changes=[])]
    pubs=snapshots(s);s['messages']=[];expected={};plan=masks_plan(N);schedule={1:plan[0],2:plan[1],st[1]:plan[2],st[2]-1:plan[3],st[2]:plan[4],st[3]:plan[5]};facts_at={1:False,st[1]:True,st[2]:False,st[3]:True};foreign_at=2
    # foreign dish must remain ambiguous before private fact
    def add(o,actual,at,tag,body,conditions=(),facts=()):s['messages'].append(dict(id=f'{o["id"]}-{tag}',before_dish=at,signature=o['signature'],order_id=o['id'],intended_recipient=o['id'],actual_recipient=actual,text='\n\n'.join(body),conditions=list(conditions),dish_facts=list(facts)))
    for j,o in enumerate(s['orders']):
        pid=o['id'];order=[o['roles'][k] for k in ROLES]+[g for g in G if g not in o['roles'].values()];masks=[set(G) for _ in ROLES];expected[pid]={}
        for at,d in enumerate(s['dishes'],1):
            body=[r.choice(INTRO[d['stage']-1])];conds=[];facts=[]
            if at in schedule:
                after=[{order[k] for k in mask} for mask in schedule[at]]
                for q,(before,now) in enumerate(zip(masks,after)):
                    if before!=now:
                        t,c,_=clause(ROLES[q],before,now,pubs[at],names,at);body.append(t);conds+=c
                masks=after
            # Equal-quality extra facts, on the same ambiguous dishes for every player.
            if at in facts_at:
                desired=facts_at[at];pool=[g for g in d['public_preferences']['neutral'] if (g in d['eaters'])==desired];g=r.choice(pool);t,f=food_text(d,g,desired,names,r);body.append(t);facts.append(f)
            if at==1:body.append('Серебро можешь сохранить до следующей перемены. Но не забывай: бездействие при дворе вызывает вопросы.')
            if len(body)==1:
                # useful current-dish reminder, not an artificial response to player action
                g=r.choice(d['public_preferences']['love']);t,f=food_text(d,g,True,names,r);body.append(t);facts.append(f)
            add(o,pid,at,f'L{at:02}',body,conds,facts)
            if at==st[2]-1: # equal extra reminder about a resolved role
                g=o['roles']['side2'];add(o,pid,at,'REM',[f'И ещё одно напоминание. **Вторая второстепенная цель — {names[g]}.**'],[dict(role='side2',field='id',op='eq',value=g,snapshot_before_dish=at)])
            expected[pid][at]=[set(x) for x in masks]
        d=s['dishes'][foreign_at-1];pool=[g for g in d['public_preferences']['neutral'] if g in d['eaters']];g=r.choice(pool);t,f=food_text(d,g,True,names,r);add(o,s['orders'][(j+1)%p]['id'],foreign_at,'X',['Пусть эта записка останется между нами.',t],facts=[f])
    s['messages'].sort(key=lambda m:(m['before_dish'],m['id']));s['timeline']=[{'type':'briefing'}]+[{'type':t,'dish_id':d['id']} for d in s['dishes'] for t in ('before','after')]+[{'type':'final'}]
    return s,expected,minima

def validate(s,expected,schema):
    jsonschema.validate(s,schema);G=[g['id'] for g in s['guests']];pub=snapshots(s);perms=list(it.permutations(G,5));count=[]
    for o in s['orders']:
        alive=perms;track=[]
        for d in s['dishes']:
            at=d['index'];msgs=[m for m in s['messages'] if m['actual_recipient']==o['id'] and m['before_dish']==at]
            for m in msgs:
                for f in m['dish_facts']:assert (f['guest_id'] in next(x for x in s['dishes'] if x['id']==f['dish_id'])['eaters'])==f['eats']
                if m['order_id']!=o['id']:assert not m['conditions'];continue
                for c in m['conditions']:
                    k=ROLES.index(c['role']);v=c['value'];field=c['field'];snap=pub[c['snapshot_before_dish']];alive=[a for a in alive if ((a[k] if field=='id' else snap[a[k]][field])==v)==(c['op']=='eq')]
            actual=[{a[k] for a in alive} for k in range(5)];assert actual==expected[o['id']][at],(s['id'],o['id'],at,actual,expected[o['id']][at]);assert tuple(o['roles'][k] for k in ROLES) in alive;track.append([list(map(len,actual)),len(alive)])
        count.append(track)
    assert all(x==count[0] for x in count);return count[0]

def main():
    schema=json.loads((R/'scenario.schema.json').read_text());schema['properties']['schema_version']['enum']=sorted(set(schema['properties']['schema_version']['enum']+['0.3.5']));schema['properties']['guest_count']={'enum':[5,6]};dump(R/'scenario.schema.json',schema)
    catalog=json.loads((R/'playtest_catalog.json').read_text());entries=[];report={};out=R/'small_playtest';out.mkdir(exist_ok=True)
    for p in (2,3):
        arr=[e for e in catalog if e['batch']=='main' and e['player_count']==p];mins=[];profiles=[];letters=0
        for i,e in enumerate(arr):
            s,expected,m=generate(json.loads((R/e['path']).read_text()),i);profile=validate(s,expected,schema);profiles.append(profile);mins+=m;letters+=len(s['messages']);path=out/(s['id']+'.json');dump(path,s);entries.append(dict(id=s['id'],title=s['title'],player_count=p,path='small_playtest/'+path.name,schema_version=s['schema_version'],batch='small',stage_lengths=s['rules']['stage_lengths'],stage_slots=s['rules']['stage_slots'],budget_policy='carry',exclusive_rule=s['rules']['exclusive_rule']))
        assert all(x==profiles[0] for x in profiles);report[str(p)]=dict(scenarios=len(arr),orders=len(mins),letters=letters,minimum_actions_histogram=dict(collections.Counter(mins)),candidate_schedule=profiles[0]);print(p,report[str(p)],flush=True)
    dump(R/'small_catalog.json',entries);dump(R/'tests'/'small_profiles_report.json',report)
if __name__=='__main__':main()
