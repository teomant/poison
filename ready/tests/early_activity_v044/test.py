import copy, json, sys, csv, collections
from pathlib import Path
import numpy as np
import jsonschema
root=Path(sys.argv[1]).resolve();out=Path(__file__).parent
sys.path.insert(0,str(root/'source'));sys.path.insert(0,str(out))
import simulation as sim
from generate_drama import snapshot, ROLES
from validate_drama import belief_track
from render_letters import render

def variant(s):
    pub=snapshot(s); before=[belief_track(s,o,pub)[0] for o in s['orders']]
    for role in ('side1','ally','side2'):
        r=ROLES.index(role)
        if any(tr[0]['candidates'][r]==1 for tr in before): continue
        a=copy.deepcopy(s)
        for o in a['orders']:
            m=next((m for m in a['messages'] if m['actual_recipient']==o['id']==m['order_id'] and m['before_dish']==1),None)
            if m is None: break
            m['conditions'].append(dict(role=role,field='id',op='eq',value=o['roles'][role],snapshot_before_dish=1));m['text']=render(a,m)
        else:
            try: after=[belief_track(a,o,pub)[0] for o in a['orders']]
            except AssertionError: continue
            if any(t[0]['candidates'][0]<=1 or t[0]['candidates'][1]<=1 or t[0]['candidates'][r]!=1 for t in after):continue
            if any(max(t[i]['assignments'] for t in after)/min(t[i]['assignments'] for t in after)>1.25 for i in range(len(a['dishes']))):continue
            if any([x['candidates'] for x in tr]!=[x['candidates'] for x in after[0]] for tr in after):continue
            if any(t[-1]['assignments']!=1 for t in after):continue
            assert all(y['assignments']<=x['assignments'] for b,c in zip(before,after) for x,y in zip(b,c))
            a['source']['early_known_role']=role
            return a,role
    return None,None

def main():
    cat=json.loads((root/'release_catalog.json').read_text()); schema=json.loads((root/'scenario.schema.json').read_text());rows=[];eligible=[]
    budgets={'equal':(35,35,35,35),'front':(50,40,30,20)}
    for i,e in enumerate(cat):
        s=json.loads((root/e['path']).read_text()); a,role=variant(s)
        if a:
            jsonschema.validate(a,schema);eligible.append(dict(id=s['id'],players=s['player_count'],role=role))
        for hint,obj in [('original',s)]+([('early',a)] if a else []):
            A,o,L,slots,B,PR=sim.data(obj)
            for budget,inc in budgets.items():
                for mi,mode in enumerate(('ev','linear','bold')):
                    sim.rng=np.random.default_rng(191100+i*10+mi)
                    r=sim.sim(A,o,L,slots,64,mode,2,1,B,PR,inc)
                    rows.append(dict(id=e['id'],players=e['player_count'],curve=e['curve'],mode=mode,budget=budget,hint=hint,eligible=bool(a),**r))
        if (i+1)%10==0: print(i+1,len(eligible),flush=True)
    with (out/'results.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/'eligible.json').write_text(json.dumps(eligible,ensure_ascii=False,indent=2));print('games',sum(x['games'] for x in rows),'eligible',collections.Counter(x['players'] for x in eligible),flush=True)
if __name__=='__main__':main()
