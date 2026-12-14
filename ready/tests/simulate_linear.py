"""Simplified first-price bidding proxy; no negotiation, transfers or collusion.
Each match has mixed strategies, posterior over role permutations and known food clues.
Not a proof of human balance. Reproducible via seed; no runtime dependencies except NumPy.
"""
import sys,json,itertools,collections,math,time
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'source'))
from generate_flexible import build,PROFILES,source_data
from test_visual import G,ROLES
PERM=np.array(list(itertools.permutations(range(6),5)));MASK=np.array([[(g in p) for g in range(6)] for p in itertools.combinations(range(6),4)],bool)
WEIGHTS=np.array([-6.,3.,1.2,1.2,-1.4]); STR=['early','balanced','wait','selective']; TEMPO=np.array([[1.7,1.25,.85,.65],[1,1,1,1],[.12,.35,1.25,2.1],[.85,.95,1.15,1.25]])

def prep(b):
 n=b['player_count'];D=b['dishes'];roles=np.array([[G.index(o['roles'][k]) for k in ROLES] for o in b['orders']]);full={g['id']:g['public_initial']|g['hidden_initial'] for g in b['guests']};eat=np.array([[g in d['eaters'] for g in G] for d in D]);pr=np.zeros((len(D),n,6));w=pr.copy();pp=pr.copy()
 for t,d in enumerate(D):
  for p in range(n):
   pid=f'P{p+1}';ms=[m for m in b['messages'] if m['actual_recipient']==pid and m['before_dish']<=t+1];allowed=np.ones(len(PERM),bool)
   for m in ms:
    if m['order_id']!=pid:continue
    for c in m['conditions']:
     k=ROLES.index(c['role']);ok=np.array([((g if c['field']=='id' else full[g][c['field']])==c['value'])==(c['op']=='eq') for g in G]);allowed &= ok[PERM[:,k]]
   arr=PERM[allowed]; assert len(arr)
   for k in range(5):
    dist=np.bincount(arr[:,k],minlength=6)/len(arr);w[t,p]+=dist*WEIGHTS[k]
    if k==0:pp[t,p]=dist
   prefs=d['public_preferences'];valid=np.ones(len(MASK),bool)
   for g in prefs['love']:valid&=MASK[:,G.index(g)]
   for g in prefs['dislike']:valid&=~MASK[:,G.index(g)]
   for m in ms:
    for f in m['dish_facts']:
     if f['dish_id']==d['id']:valid&=MASK[:,G.index(f['guest_id'])]==f['eats']
   assert valid.any();pr[t,p]=MASK[valid].mean(axis=0)
 return roles,eat,pr,w,pp

def simulate(b,reps,rng,exclusive=True,threshold=2):
 n=b['player_count'];D=b['dishes'];roles,eat,pr,w,pp=prep(b);r=b['rules'];strategy=rng.integers(0,4,(reps,n)); # mixed, random seats
 bal=np.full((reps,n),r['starting_money'],float);net=np.zeros((reps,6),int);own=np.zeros((reps,n,6));wins=np.zeros((reps,n),int);early=np.zeros((reps,n),int);sp=np.zeros((reps,n));exp=np.zeros((reps,n));off=np.zeros((reps,4));filled=np.zeros((reps,4));exclusive_count=np.zeros(reps);moneylost=np.zeros(reps);noearly=np.ones(reps,bool);stprev=-1
 for t,d in enumerate(D):
  stage=d['stage']-1;s=d['auction_slots'];remaining=len(D)-t
  if stage!=stprev:
   if stprev>=0 and r['budget_policy']=='reset':moneylost+=bal.sum(axis=1);bal[:]=0
   bal+=r['stage_income'];stprev=stage
  # Estimate own cumulative effects only; no hidden opponent effects or actual future menus.
  # Penalize adding effects where employer might already be at risk, and value correction.
  weights=w[t][None,:,:]-2.0*pp[t][None,:,:]*(own>=1)
  value=(weights*pr[t][None,:,:]).sum(axis=2);action=np.where(value>=0,1,-1)
  strength=np.abs(value); future=sum(x['stage']==stage+1 for x in D[t:])
  budget_horizon=future if r['budget_policy']=='reset' else remaining
  # strategy-dependent urgency; bid as fraction of liquid resources, capped at current balance.
  pace=TEMPO[strategy,stage]; desirability=np.clip(.35+strength/2.8,.25,1.65)
  desire=np.where(strategy==3, np.clip(strength/1.45,0,1.9),desirability)
  noise=rng.lognormal(0,.34,(reps,n)); bid=np.floor(np.minimum(bal,bal/np.maximum(1,budget_horizon)*pace*desire*noise*1.65)).astype(int)
  # low-value opportunities: pass more often; zero actions rare bluff.
  bid=np.where((strength<.20)&(rng.random((reps,n))<.75),0,bid);bid=np.where((strategy==2)&(stage<2)&(rng.random((reps,n))<.45),0,bid)
  bid=np.where((strategy==3)&(strength<.55),0,bid)
  off[:,stage]+=(bid>0).sum(axis=1);rank=np.argsort(-(bid+rng.random((reps,n))*.001),axis=1);win=np.zeros_like(bid,bool);np.put_along_axis(win,rank[:,:min(s,n)],True,axis=1);win&=bid>0;pay=bid*win
  if exclusive and d.get('exclusive_allowed',False):
   # Offer alternative exclusive bid, one effect only. Highest exclusive wins if greater than combined normal bids.
   denial=np.clip(strength/3,.1,1.0);offer=np.floor(np.minimum(bal,bid*(1.35+.9*denial)*rng.uniform(.9,1.2,(reps,n)))).astype(int)
   offer=np.where((bid>0)&(rng.random((reps,n))<.60),offer,0);ix=np.argmax(offer,axis=1);mx=offer[np.arange(reps),ix];use=mx>pay.sum(axis=1)
   if np.any(use):
    win[use]=False;win[np.flatnonzero(use),ix[use]]=True;pay[use]=0;pay[np.flatnonzero(use),ix[use]]=mx[use];exclusive_count+=use
  bal-=pay;sp+=pay;filled[:,stage]+=win.sum(axis=1);wins+=win
  if stage<2:early+=win;noearly&=~win.any(axis=1)
  act=action*win;act=np.where((strength<.25)&(rng.random((reps,n))<.35),0,act)
  net+=act.sum(axis=1)[:,None]*eat[t];own+=act[:,:,None]*eat[t][None,None,:]
  exp+=win*(action*value)
 states=np.where(net>=threshold,2,np.where(net>=1,1,0));rs=states[:,roles];alive=rs[:,:,0]<2;score=np.take([0,2,5],rs[:,:,1])+np.take([0,1,2],rs[:,:,2])+np.take([0,1,2],rs[:,:,3])+np.take([2,1,0],rs[:,:,4]);score=np.where(alive,score,-1);best=score.max(axis=1);eligible=(score==best[:,None])&alive;money=np.where(eligible,bal,-1);winners=eligible&(money==money.max(axis=1)[:,None]);
 out={'games':reps,'all_lose':int((~alive.any(axis=1)).sum()),'full_order':int((score==11).any(axis=1).sum()),'dead_guests':int((states==2).sum()),'main_dead':int((rs[:,:,1]==2).sum()),'patron_alive':int(alive.sum()),'players':reps*n,'early_no_sale':int(noearly.sum()),'exclusive':int(exclusive_count.sum()),'wins':int(wins.sum()),'early_wins':int(early.sum()),'spent':float(sp.sum()),'expired':float(moneylost.sum()),'off_by_stage':off.sum(axis=0).tolist(),'fills_by_stage':filled.sum(axis=0).tolist(),'dishes_by_stage':[sum(d['stage']==j for d in D)*reps for j in range(1,5)],'slots_by_stage':[sum(d['auction_slots'] for d in D if d['stage']==j)*reps for j in range(1,5)]}
 for j,name in enumerate(STR):
  mask=strategy==j;out[name]=[int(mask.sum()),float((winners/np.maximum(1,winners.sum(axis=1)[:,None]))[mask].sum()),int(wins[mask].sum()),int(early[mask].sum()),float(sp[mask].sum()),int((early[mask]==0).sum()),int(alive[mask].sum())]
 return out

def add(a,b):
 for k,v in b.items():
  if isinstance(v,list):a[k]=(np.array(a.get(k,[0]*len(v)))+v).tolist()
  else:a[k]=a.get(k,0)+v

def run():
 data=source_data(0);cases=[]
 for p in PROFILES:cases.append((p,'carry','clear',True,False,2))
 cases += [('4332',x,'clear',True,False,2) for x in ['reset','front']]+[('4332','carry',x,True,False,2) for x in ['vague','exact']]+[('4332','carry','clear',False,False,2),('4332','carry','clear',True,True,2),('4332','carry','clear',True,False,3),('5433','carry','clear',True,True,2),('3222W','carry','clear',True,True,2)]
 results=[];rng=np.random.default_rng(7741)
 for profile,policy,clarity,exclusive,scale,threshold in cases:
  for n in range(2,7):
   a={};subset=[(i,s) for i,s in enumerate(data) if s['players']==n][:6]
   for i,s in subset:
    b=build(s,i,profile,policy,clarity,exclusive,scale);add(a,simulate(b,160,rng,exclusive,threshold))
   results.append(dict(profile=profile,policy=policy,clarity=clarity,exclusive_allowed=exclusive,scale=scale,threshold=threshold,n=n,**a))
  print(profile,policy,clarity,exclusive,scale,threshold,flush=True)
  (R/'tests/auction_simulation.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':run()
