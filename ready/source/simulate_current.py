"""Heuristic comparison of relative outcomes, not a measurement of human enjoyment."""
import argparse,csv,json
import numpy as np
import simulate_drama as sd
from generate_drama import R

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--repeats',type=int,default=16);pa.add_argument('--per-curve',type=int,default=2);a=pa.parse_args();rows=[]
    cat=json.loads((R/'current_catalog.json').read_text());counts={}
    for i,e in enumerate(cat):
        k=(e['player_count'],e['curve']);counts[k]=counts.get(k,0)+1
        if counts[k]>a.per_curve:continue
        s=json.loads((R/e['path']).read_text());A,o,L,slots,B,P=sd.data(s)
        for mi,mode in enumerate(('ev','linear','bold')):
            for H,T in ((1,2),(1,3),(2,3),(2,4)):
                sd.rng=np.random.default_rng(41000+i*10+mi)
                r=sd.sim(A,o,L,slots,a.repeats,mode,T,H,B,P)
                rows.append(dict(id=s['id'],players=s['player_count'],curve=e['curve'],public=e['public_level'],private=e['private_level'],mode=mode,hurt=H,death=T,dishes=len(slots),**r))
    with (R/'tests'/'compact_simulation.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('games',sum(x['games'] for x in rows),'scenarios',len({x['id'] for x in rows}))
if __name__=='__main__':main()
