"""Paired scenario comparison. Run: python source/simulate_information.py --per-cell 2 --repeats 24"""
import argparse,csv,json,itertools
import numpy as np
import simulate_drama as sd
from information_profiles import variant,LEVELS,R,MIXED

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--per-cell',type=int,default=2);pa.add_argument('--repeats',type=int,default=24);pa.add_argument('--mixed',action='store_true');a=pa.parse_args();rows=[]
    cat=json.loads((R/'drama_catalog.json').read_text());bases=[e for e in cat if int(e['id'].split('-')[-1])<=a.per_cell]
    for k,e in enumerate(bases):
        base=json.loads((R/e['path']).read_text());A,o,L,slots,B,PR=sd.data(base)
        for public,private,mixed in ([(m,m,m) for m in MIXED] if a.mixed else [(x,y,None) for x,y in itertools.product(LEVELS,repeat=2)]):
            s=variant(base,public,private,mixed);G=[g['id'] for g in s['guests']];N=len(G);p=s['player_count'];D=len(s['dishes']);PR=np.zeros((D,p,N))
            for t,d in enumerate(s['dishes']):
                for j in range(p):
                    y=set(d['public_preferences']['love']);n=set(d['public_preferences']['dislike'])
                    for m in s['messages']:
                        if m['actual_recipient']==f'P{j+1}' and m['before_dish']<=t+1:
                            for f in m['dish_facts']:
                                if f['dish_id']==d['id']:(y if f['eats'] else n).add(f['guest_id'])
                    u=set(G)-y-n;PR[t,j]=[1 if g in y else 0 if g in n else (4-len(y))/max(1,len(u)) for g in G]
            for mode in ('ev','linear','bold'):
                for H,T in [(1,2),(1,3),(2,3),(2,4)]:
                    sd.rng=np.random.default_rng(93000+k*100+('ev','linear','bold').index(mode));ret=sd.sim(A,o,L,slots,a.repeats,mode,T,H,B,PR)
                    rows.append(dict(id=s['id'],base=e['id'],players=p,curve=s['source']['curve'],public=public,private=private,hurt=H,death=T,mode=mode,dishes=D,early_slots=sum(slots[:sum(L[:2])]),late_slots=sum(slots[sum(L[:2]):]),**ret))
        if (k+1)%5==0:print(k+1,'/',len(bases),flush=True)
    with (R/'tests'/('mixed_information_simulation.csv' if a.mixed else 'information_simulation.csv')).open('w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('games',sum(x['games'] for x in rows),flush=True)
if __name__=='__main__':main()
