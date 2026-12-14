"""Optimistic structural feasibility, not strategy. Other players have no actions;
player may win any desired dish, one effect per dish. If infeasible, test ideal coalition
using all available normal seats. Exact integer feasibility; no monetary/knowledge constraints."""
from pathlib import Path
import json,collections,numpy as np
from scipy.optimize import milp,Bounds,LinearConstraint
R=Path(__file__).resolve().parents[1]
cache={}; report=collections.defaultdict(collections.Counter)
for e in json.loads((R/'playtest_catalog.json').read_text()):
 s=json.loads((R/e['path']).read_text());d=s['dishes'];n=len(d);G='ABCDEF';A=np.array([[int(g in x['eaters']) for x in d] for g in G]);slots=np.array([x['auction_slots'] for x in d]);
 for o in s['orders']:
  roles=o['roles'];ix=[G.index(roles[k]) for k in ('patron','main','side1','side2','ally')];M=A[ix];key=(tuple(map(tuple,M)),tuple(slots))
  if key in cache:solo,coal=cache[key]
  else:
   mat=np.block([[M,np.zeros_like(M)],[np.eye(n),-np.eye(n)],[-np.eye(n),-np.eye(n)]]);lo=np.r_[[-np.inf,2,2,2,-np.inf],np.full(2*n,-np.inf)];hi=np.r_[[1,np.inf,np.inf,np.inf,0],np.zeros(2*n)];obj=np.r_[np.zeros(n),np.ones(n)]
   def solve(cap):
    z=milp(obj,integrality=np.ones(2*n),bounds=Bounds(np.r_[-cap,np.zeros(n)],np.r_[cap,cap]),constraints=LinearConstraint(mat,lo,hi),options={'time_limit':2})
    if z.status not in (0,2):raise RuntimeError(z.message)
    return int(round(z.fun)) if z.success else None
   solo=solve(np.ones(n));coal=solo if solo is not None else solve(slots);cache[key]=solo,coal
  a=report[e['batch']];a['orders']+=1;a['solo_feasible']+=solo is not None;a['coalition_feasible']+=coal is not None
  if solo is not None:a['solo_min_actions_sum']+=solo;a['solo_min_actions_max']=max(a['solo_min_actions_max'],solo);a[f'min_{solo}']+=1
out={k:dict(v) for k,v in report.items()};(R/'tests/reachability.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
