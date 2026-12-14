"""Simplified first-price bidding proxy; no negotiation, transfers or collusion.
Each match has mixed strategies, posterior over role permutations and known food clues.
Not a proof of human balance. Reproducible via seed; no runtime dependencies except NumPy.
"""
import sys,json,itertools,collections,math,time
from pathlib import Path
import numpy as np
from scipy.special import ndtr
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'source'))
from generate_flexible import build,PROFILES,source_data
from test_visual import G,ROLES
PERM=np.array(list(itertools.permutations(range(6),5)));MASK=np.array([[(g in p) for g in range(6)] for p in itertools.combinations(range(6),4)],bool)
WEIGHTS=np.array([-6.,3.,1.2,1.2,-1.4]); STR=['early','balanced','wait','selective']; TEMPO=np.array([[1.7,1.25,.85,.65],[1,1,1,1],[.12,.35,1.25,2.1],[.85,.95,1.15,1.25]])

def prep(b):
 n=b['player_count'];D=b['dishes'];roles=np.array([[G.index(o['roles'][k]) for k in ROLES] for o in b['orders']]);full={g['id']:g['public_initial']|g['hidden_initial'] for g in b['guests']};eat=np.array([[g in d['eaters'] for g in G] for d in D]);pr=np.zeros((len(D),n,6));w=pr.copy();pp=pr.copy();roleprob=np.zeros((len(D),n,5,6))
 for t,d in enumerate(D):
  for p in range(n):
   pid=f'P{p+1}';ms=[m for m in b['messages'] if m['actual_recipient']==pid and m['before_dish']<=t+1];allowed=np.ones(len(PERM),bool)
   for m in ms:
    if m['order_id']!=pid:continue
    for c in m['conditions']:
     k=ROLES.index(c['role']);ok=np.array([((g if c['field']=='id' else full[g][c['field']])==c['value'])==(c['op']=='eq') for g in G]);allowed &= ok[PERM[:,k]]
   arr=PERM[allowed]; assert len(arr)
   for k in range(5):
    dist=np.bincount(arr[:,k],minlength=6)/len(arr);w[t,p]+=dist*WEIGHTS[k];roleprob[t,p,k]=dist
    if k==0:pp[t,p]=dist
   prefs=d['public_preferences'];valid=np.ones(len(MASK),bool)
   for g in prefs['love']:valid&=MASK[:,G.index(g)]
   for g in prefs['dislike']:valid&=~MASK[:,G.index(g)]
   for m in ms:
    for f in m['dish_facts']:
     if f['dish_id']==d['id']:valid&=MASK[:,G.index(f['guest_id'])]==f['eats']
   assert valid.any();pr[t,p]=MASK[valid].mean(axis=0)
 return roles,eat,pr,w,pp,roleprob

def simulate(b,reps,rng,exclusive=True,threshold=2,population="mixed",all_wait=False):
 n=b['player_count'];D=b['dishes'];roles,eat,pr,w,pp,roleprob=prep(b);r=b['rules'];strategy=np.full((reps,n),2) if all_wait else rng.integers(0,4,(reps,n)); # mixed, random seats
 bal=np.full((reps,n),r['starting_money'],float);net=np.zeros((reps,6),int);own=np.zeros((reps,n,6));wins=np.zeros((reps,n),int);early=np.zeros((reps,n),int);sp=np.zeros((reps,n));exp=np.zeros((reps,n));off=np.zeros((reps,4));filled=np.zeros((reps,4));exclusive_count=np.zeros(reps);moneylost=np.zeros(reps);noearly=np.ones(reps,bool);stprev=-1; unknown=np.zeros((reps,n,6)); risk=rng.choice([.60,1.0,1.50],(reps,n),p=([.3,.5,.2] if population=="mixed" else [.65,.3,.05] if population=="bold" else [.05,.3,.65])); bias=rng.choice([-.16,.0,.16],(reps,n),p=([.2,.35,.45] if population=="mixed" else [.05,.15,.8] if population=="bold" else [.65,.3,.05]));attack_count=np.zeros(reps);defend_count=np.zeros(reps)
 for t,d in enumerate(D):
  stage=d['stage']-1;s=d['auction_slots'];remaining=len(D)-t
  if stage!=stprev:
   if stprev>=0 and r['carry_limit'] is not None:moneylost+=np.maximum(0,bal-r['carry_limit']).sum(axis=1);bal=np.minimum(bal,r['carry_limit'])
   bal+=r['stage_income'];stprev=stage
  # Beliefs use only public counts, own recorded effects, revealed clues, and
  # a prior on other players' actions. Future slots are not read from hidden menu.
  # Estimate final-state probabilities with a continuity-corrected normal approximation.
  # Risk <1: less averse to loss of employer; risk >1: more averse.
  future_unknown=(remaining-1)*.62*1.3 + max(0,s-1)*.62
  mu=own + bias[:,:,None]*(unknown+future_unknown)
  sd=np.sqrt(.78*(unknown+future_unknown)+.10)
  role=roleprob[t][None,:,:,:]
  def utility(delta):
   m=mu+delta
   dead=1-ndtr((threshold-.5-m)/sd);healthy=ndtr((.5-m)/sd);hurt=1-healthy-dead
   if np.isscalar(delta) and delta==0: pass
   else:
    dead0=1-ndtr((threshold-.5-mu)/sd);healthy0=ndtr((.5-mu)/sd)
    dead=pr[t][None,:,:]*dead+(1-pr[t][None,:,:])*dead0
    healthy=pr[t][None,:,:]*healthy+(1-pr[t][None,:,:])*healthy0;hurt=1-healthy-dead
   patron=1-(role[:,:,0,:]*dead).sum(axis=2)
   main=(role[:,:,1,:]*(5*dead+2*hurt)).sum(axis=2)
   side=(role[:,:,2:4,:]*(2*dead+hurt)[:,:,None,:]).sum(axis=(2,3))
   ally=(role[:,:,4,:]*(2*healthy+hurt)).sum(axis=2)
   return np.maximum(patron,0)**risk*(main+side+ally)
  u0=utility(0);plus=utility(1)-u0;minus=utility(-1)-u0
  # A proportion of agents prioritize offensive objectives; no perfect knowledge of targets.
  plus+=np.maximum(0,1-risk)*.65;minus+=np.maximum(0,risk-1)*.15
  value=np.where(plus>=minus,plus,-minus);action=np.where(plus>=minus,1,-1)
  strength=np.maximum(0,np.maximum(plus,minus))*4
  future=sum(x['stage']==stage+1 for x in D[t:])
  budget_horizon=future if r['budget_policy']=='reset' else (future+max(0,remaining-future)*.40 if r['budget_policy']=='cap15' else remaining)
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
  net+=act.sum(axis=1)[:,None]*eat[t];own+=act[:,:,None]*eat[t][None,None,:];unknown+=(win.sum(axis=1)[:,None]-win)[:,:,None]*eat[t][None,None,:];attack_count+=(act>0).sum(axis=1);defend_count+=(act<0).sum(axis=1)
  exp+=win*(action*value)
 states=np.where(net>=threshold,2,np.where(net>=1,1,0));rs=states[:,roles];alive=rs[:,:,0]<2;score=np.take([0,2,5],rs[:,:,1])+np.take([0,1,2],rs[:,:,2])+np.take([0,1,2],rs[:,:,3])+np.take([2,1,0],rs[:,:,4]);score=np.where(alive,score,-1);best=score.max(axis=1);eligible=(score==best[:,None])&alive;money=np.where(eligible,bal,-1);winners=eligible&(money==money.max(axis=1)[:,None]);
 out={'games':reps,'same_actions_all_lose_at_3':int((~(net[:,roles[:,0]]<3).any(axis=1)).sum()),'same_actions_dead_at_3':int((net>=3).sum()),'attack':int(attack_count.sum()),'defend':int(defend_count.sum()),'all_lose':int((~alive.any(axis=1)).sum()),'full_order':int((score==11).any(axis=1).sum()),'dead_guests':int((states==2).sum()),'main_dead':int((rs[:,:,1]==2).sum()),'patron_alive':int(alive.sum()),'players':reps*n,'early_no_sale':int(noearly.sum()),'exclusive':int(exclusive_count.sum()),'wins':int(wins.sum()),'early_wins':int(early.sum()),'spent':float(sp.sum()),'expired':float(moneylost.sum()),'off_by_stage':off.sum(axis=0).tolist(),'fills_by_stage':filled.sum(axis=0).tolist(),'dishes_by_stage':[sum(d['stage']==j for d in D)*reps for j in range(1,5)],'slots_by_stage':[sum(d['auction_slots'] for d in D if d['stage']==j)*reps for j in range(1,5)]}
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
 cases=[(*c,'mixed') for c in cases]+[('4332','carry','clear',True,False,2,p) for p in ['bold','cautious']]+[('4422','carry','clear',True,False,2,p) for p in ['bold','cautious']]+[('4332','reset','clear',True,False,2,p) for p in ['bold','cautious']]
 cases += [('4332','cap15','clear',True,False,2,'mixed'),('4422','cap15','clear',True,False,2,'mixed'),('4422H','carry','clear',True,True,2,'mixed'),('4332H','carry','clear',True,True,2,'mixed'),('5433H','carry','clear',True,True,2,'mixed'),('4422H','carry','clear',False,True,2,'mixed'),('4422M','carry','clear',True,True,2,'mixed'),('4422T','carry','clear',True,True,2,'mixed'),('4322M','carry','clear',True,True,2,'mixed')]
 cases=[(*c,False) for c in cases]+[(p,b,'clear',True,False,2,'mixed',True) for p in ['3333','4332','4422','4422H','4422M'] for b in ['carry','reset','cap15']]
 results=[];rng=np.random.default_rng(7741)
 for profile,policy,clarity,exclusive,scale,threshold,population,all_wait in cases:
  for n in range(2,7):
   a={};subset=[(i,s) for i,s in enumerate(data) if s['players']==n][:6]
   for i,s in subset:
    b=build(s,i,profile,policy,clarity,exclusive,scale);add(a,simulate(b,160,rng,exclusive,threshold,population,all_wait))
   results.append(dict(profile=profile,policy=policy,clarity=clarity,exclusive_allowed=exclusive,scale=scale,threshold=threshold,population=population,all_wait=all_wait,n=n,**a))
  print(profile,policy,clarity,exclusive,scale,threshold,population,all_wait,flush=True)
  (R/'tests/auction_simulation_ev.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':run()
