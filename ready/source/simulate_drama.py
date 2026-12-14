import numpy as np,itertools as it,json,csv
from pathlib import Path
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.special import ndtr
from functools import lru_cache
from generate_drama import R, ROLES, snapshot
from validate_drama import belief_track
out=Path(__file__).resolve().parents[1]/"tests"; rng=np.random.default_rng(162026)
profiles={2:([3,2,2,1],[2,1,1,2,1,1,1,1]),3:([3,3,2,2],[2,2,1,2,2,1,1,1,1,1])}
def sim(A,o,L,slots,R,mode,T,H,B,PR):
 D,N=A.shape;n=len(o);st=np.repeat(np.arange(4),L);strat=rng.integers(0,3,(R,n));bal=np.zeros((R,n));own=np.zeros((R,n,N));net=np.zeros((R,N),int);unk=np.zeros_like(own);wins=np.zeros((R,n),int);early=np.zeros_like(wins);empty=np.zeros(R);ex=np.zeros(R);cancel=np.zeros(R);att=np.zeros(R);defn=np.zeros(R);risk=rng.choice([.65,1,1.5],(R,n));tempo=np.array([[1.7,1.25,.85,.65],[1,1,1,1],[.12,.35,1.25,2.1]])
 early_fill=0;late_fill=0;early_spend=0;late_spend=0;flip=0;flip_n=0
 for t,s in enumerate(slots):
  stage=st[t];rem=D-t
  if t==0 or stage!=st[t-1]:bal+=35
  role=B[t];pr=PR[t]
  if t>0:
   prevrole=B[t-1];weight=np.array([-4,3,1.3,1.3,-1.2])[None,:,None]
   old=((prevrole*weight).sum(1)*pr).sum(1);new=((role*weight).sum(1)*pr).sum(1)
   flip+=int(((old*new<0)&(abs(old)>.15)&(abs(new)>.15)).sum());flip_n+=n
  if mode=='linear':
   u=(role*np.array([-4,3,1.3,1.3,-1.2])[None,:,None]).sum(1);plus=(u*pr).sum(1)[None]+rng.normal(0,.35,(R,n));minus=-plus
  else:
   future=(rem-1)*(A[t].sum()/N)*min(1.3,n-1)+max(0,s-1)*.5;mu=own+(-.06 if mode=='ev' else .12)*(unk+future);sd=np.sqrt(.78*(unk+future)+.15);r=role[None];p=pr[None]
   def utility(delta):
    dead0=1-ndtr((T-.5-mu)/sd);h0=ndtr((H-.5-mu)/sd);dead=p*(1-ndtr((T-.5-mu-delta)/sd))+(1-p)*dead0;h=p*ndtr((H-.5-mu-delta)/sd)+(1-p)*h0;hurt=1-h-dead;patron=1-(r[:,:,0]*dead).sum(2);v=(r[:,:,1]*(5*dead+2*hurt)).sum(2)+(r[:,:,2:4]*(2*dead+hurt)[:,:,None]).sum((2,3))+(r[:,:,4]*(2*h+hurt)).sum(2);return np.maximum(patron,0)**risk*v
   u0=utility(0);plus=utility(1)-u0+(.2 if mode=='bold' else 0);minus=utility(-1)-u0
  act=np.where(plus>=minus,1,-1);v=np.maximum(0,np.maximum(plus,minus))*(1.5 if mode=='linear' else 4);des=np.clip(.35+v/2.8,.25,1.65);bid=np.floor(np.minimum(bal,bal/rem*tempo[strat,stage]*des*rng.lognormal(0,.34,(R,n))*1.65)).astype(int);bid=np.where((v<.2)&(rng.random((R,n))<.75),0,bid);bid=np.where((strat==2)&(stage<2)&(rng.random((R,n))<.45),0,bid)
  b2=np.zeros_like(bid)
  if s==2:b2=np.where((rng.random((R,n))<np.clip(v/5,0,.65))&(bid>0)&(bal>=2*bid),np.floor(bid*rng.uniform(.7,1,(R,n))).astype(int),0)
  bids=np.concatenate([bid,b2],1);rank=np.argsort(-(bids+rng.random(bids.shape)*.001),axis=1);w=np.zeros_like(bids,bool);np.put_along_axis(w,rank[:,:s],True,axis=1);w&=bids>0;pay=bids*w;pay=pay[:,:n]+pay[:,n:];win=w[:,:n]|w[:,n:];assert np.all(pay<=bal);ex+=(w[:,:n]&w[:,n:]).sum(1);empty+=~win.any(1);bal-=pay;early_fill+=int(w.sum()) if stage<2 else 0;late_fill+=int(w.sum()) if stage>=2 else 0;early_spend+=int(pay.sum()) if stage<2 else 0;late_spend+=int(pay.sum()) if stage>=2 else 0;wins+=win;early+=win*(stage<2)
  a=act*win;a=np.where((v<.25)&(rng.random((R,n))<.35),0,a);att+=(a>0).sum(1);defn+=(a<0).sum(1);cancel+=(a.sum(1)==0)&(np.abs(a).sum(1)>0);net+=a.sum(1)[:,None]*A[t];own+=a[:,:,None]*A[t];unk+=(win.sum(1)[:,None]-win)[:,:,None]*A[t]
 states=np.where(net>=T,2,np.where(net>=H,1,0));rs=states[:,o[:,:5]];alive=rs[:,:,0]<2;score=np.take([0,2,5],rs[:,:,1])+np.take([0,1,2],rs[:,:,2])+np.take([0,1,2],rs[:,:,3])+np.take([2,1,0],rs[:,:,4]);score=np.where(alive,score,-1);elig=(score==score.max(1)[:,None])&alive;money=np.where(elig,bal,-1);winner=elig&(money==money.max(1)[:,None]);credit=winner/np.maximum(1,winner.sum(1)[:,None]);ret=dict(games=R,guest_dead=int((states==2).sum()),guest_hurt=int((states==1).sum()),zero_eligible=int(((score.max(1)==0)&alive.any(1)).sum()),all_lose=int((~alive.any(1)).sum()),full=int((score==11).any(1).sum()),patron_alive=int(alive.sum()),main_dead=int((rs[:,:,1]==2).sum()),score=int(np.maximum(score,0).sum()),wins=int(wins.sum()),early=int(early.sum()),empty=int(empty.sum()),exclusive=int(ex.sum()),cancel=int(cancel.sum()),att=int(att.sum()),defn=int(defn.sum()))
 eligible=alive.any(1); top=score.max(1); sortedscore=np.sort(score,axis=1); contested=alive.sum(1)>=2
 ret.update(valid_games=int(eligible.sum()),contested=int(contested.sum()),topscore=int(top[eligible].sum()),margin=int((sortedscore[contested,-1]-sortedscore[contested,-2]).sum()),points_tie=int(((elig.sum(1)>1)&eligible).sum()),shared=int((winner.sum(1)>1).sum()),sole_alive=int((alive.sum(1)==1).sum()))
 for j,k in enumerate(['early','balanced','wait']):ret[k+'_n']=int((strat==j).sum());ret[k+'_win']=float(credit[strat==j].sum())
 ret.update(flip=flip,flip_n=flip_n,early_fill=early_fill,late_fill=late_fill,early_spend=early_spend,late_spend=late_spend)
 return ret
def data(s):
 G=[g['id'] for g in s['guests']];N=len(G);p=s['player_count'];ds=s['dishes'];D=len(ds);pub=snapshot(s)
 A=np.array([[int(g in d['eaters']) for g in G] for d in ds]);o=np.array([[G.index(x['roles'][k]) for k in ROLES] for x in s['orders']]);B=np.stack([belief_track(s,x,pub)[1] for x in s['orders']],axis=1);PR=np.zeros((D,p,N));
 for t,d in enumerate(ds):
  for i in range(p):
   yes=set(d['public_preferences']['love']);no=set(d['public_preferences']['dislike'])
   for m in s['messages']:
    if m['actual_recipient']==f'P{i+1}' and m['before_dish']<=t+1:
     for f in m['dish_facts']:
      if f['dish_id']==d['id']:(yes if f['eats'] else no).add(f['guest_id'])
   u=set(G)-yes-no;PR[t,i]=[1 if g in yes else 0 if g in no else (4-len(yes))/max(1,len(u)) for g in G]
 return A,o,s['rules']['stage_lengths'],[d['auction_slots'] for d in ds],B,PR
if __name__=='__main__':
 import argparse
 pa=argparse.ArgumentParser();pa.add_argument('--repeats',type=int,default=32);args=pa.parse_args();rows=[]
 cat=json.loads((R/'drama_catalog.json').read_text())
 for i,e in enumerate(cat):
  s=json.loads((R/e['path']).read_text());A,o,L,slots,B,PR=data(s)
  for mode in ['ev','bold','linear']:
   for H,T in [(1,2),(1,3),(2,3),(2,4)]:
    rng=np.random.default_rng(40000+i*100+['ev','bold','linear'].index(mode));a=sim(A,o,L,slots,args.repeats,mode,T,H,B,PR)
    rows.append(dict(id=s['id'],players=s['player_count'],guests=s['guest_count'],curve=s['source']['curve'],field=s['source']['twist_field'],hurt=H,death=T,mode=mode,dishes=len(slots),early_slots=sum(slots[:sum(L[:2])]),late_slots=sum(slots[sum(L[:2]):]),**a))
  if (i+1)%20==0:print(i+1,flush=True)
 with (out/'drama_simulation.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print('games',sum(x['games'] for x in rows))
