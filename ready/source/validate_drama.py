"""Independent truth, timing, deduction and structural checks for v0.4 scenarios."""
import itertools as it, json, math, collections
from pathlib import Path
import numpy as np
import jsonschema
from functools import lru_cache
from generate_drama import R, ROLES, PROFILES, snapshot

def schema_for():
    s=json.loads((R/'scenario.schema.json').read_text());s['properties']['schema_version']['enum']=sorted(set(s['properties']['schema_version']['enum']+['0.4.0']));s['properties']['guest_count']['enum']=[5,6,7,8];return s
@lru_cache(None)
def perms(N):return np.array(list(it.permutations(range(N),5)),dtype=np.int8)

def belief_track(s,o,pub):
    G=[g['id'] for g in s['guests']];idx={g:i for i,g in enumerate(G)};P=perms(len(G));truth=tuple(idx[o['roles'][k]] for k in ROLES);msgs=[m for m in s['messages'] if m['actual_recipient']==o['id'] and m['order_id']==o['id']];all_conditions=[(m['before_dish'],c) for m in msgs for c in m['conditions']];tracks=[];B=[];evt={};tw=s['source']['twist_before_dish'];weights=np.array([-4,3,1.3,1.3,-1.2]);
    def matches(c):
        r=ROLES.index(c['role']);f=c['field'];v=c['value'];snap=pub[c['snapshot_before_dish']];mask=np.array([(str(g if f=='id' else snap[g][f])==v)==(c['op']=='eq') for g in G]);assert mask[truth[r]],(o['id'],c);return mask[P[:,r]]
    cm=[(a,c,matches(c)) for a,c in all_conditions]
    for at,d in enumerate(s['dishes'],1):
        alive=np.ones(len(P),bool);without=np.ones(len(P),bool)
        for a,c,m in cm:
            if a<=at and c['snapshot_before_dish']<=at:
                alive&=m
                if not (a<at and c['snapshot_before_dish']==at):without&=m
        A=P[alive];W=P[without];assert len(A)>0;assert np.any((A==truth).all(axis=1));b=np.array([np.bincount(A[:,k],minlength=len(G))/len(A) for k in range(5)]);B.append(b);tracks.append(dict(candidates=[int(np.count_nonzero(x)) for x in b],assignments=len(A),entropy=float(sum(-sum(x[x>0]*np.log2(x[x>0])) for x in b))))
        if at==tw:
            assert len(W)>len(A), (s['id'],o['id'],'ineffective twist')
            old=np.array([np.bincount(W[:,k],minlength=len(G))/len(W) for k in range(5)]);evt=dict(before=len(W),after=len(A),role_count_before=[int(np.count_nonzero(x)) for x in old],role_count_after=tracks[-1]['candidates'],old_belief=old.tolist(),new_belief=b.tolist())
    assert tracks[-1]['assignments']==1
    return tracks,np.array(B),evt

def validate(s,schema):
    jsonschema.validate(s,schema);p=s['player_count'];N,L,slots=PROFILES[p];G=[g['id'] for g in s['guests']];ds=s['dishes'];oo=s['orders'];pub=snapshot(s);D=len(ds);assert len(G)==len(set(G))==s['guest_count']==N;assert len({g['name'] for g in s['guests']})==N;assert len(oo)==p;assert len({o['signature'] for o in oo})==p;assert all(len(set(o['roles'].values()))==5 and set(o['roles'].values())<=set(G) for o in oo);assert len({o['roles']['patron'] for o in oo})==len({o['roles']['main'] for o in oo})==p;assert len(ds)==sum(L);assert [d['auction_slots'] for d in ds]==sum(slots,[]);assert len(s['timeline'])==2*D+2;assert len(set(m['id'] for m in s['messages']))==len(s['messages']);
    for snap in pub.values():assert sorted(v['seat'] for v in snap.values())==list(range(1,N+1))
    for d in ds:
        e=set(d['eaters']);prefs=d['public_preferences'];assert len(e)==4;assert set(prefs['love'])<=e;assert not (set(prefs['dislike'])&e);assert sum(len(v) for v in prefs.values())==N;assert set.union(*map(set,prefs.values()))==set(G)
        for g in s['guests']:assert g['id'] in prefs[g['preferences'][d['food_id']]]
    for block in [ds]+[[d for d in ds if d['stage']==j] for j in range(1,5)]:
        counts=[sum(g in d['eaters'] for d in block) for g in G];assert max(counts)-min(counts)<=1
    for m in s['messages']:
        assert m['text'].count('**')%2==0 and '**' in m['text'];assert 1<=m['before_dish']<=D;assert m['signature']==next(o['signature'] for o in oo if o['id']==m['order_id']);assert m['intended_recipient']==m['order_id'];assert m['actual_recipient'] in {o['id'] for o in oo};
        if m['actual_recipient']!=m['order_id']:assert not m['conditions']
        for f in m['dish_facts']:
            d=next(d for d in ds if d['id']==f['dish_id']);assert (f['guest_id'] in d['eaters'])==f['eats'];assert d['index']>=m['before_dish']
        for c in m['conditions']:
            if c['snapshot_before_dish']>m['before_dish']:assert c['snapshot_before_dish']==s['source']['twist_before_dish'];assert f'№{c["snapshot_before_dish"]}' in m['text']
    tracks=[];events=[];flips=0;facts=[];counts=[];forecast_misdirect=0
    for o in oo:
        tr,B,ev=belief_track(s,o,pub);tracks.append(tr);events.append(ev);own=[m for m in s['messages'] if m['actual_recipient']==o['id']];counts.append(len(own));assert len(own)==D+2
        unique={(f['dish_id'],f['guest_id']) for m in own for f in m['dish_facts'] if f['guest_id'] in next(d for d in ds if d['id']==f['dish_id'])['public_preferences']['neutral']};facts.append(len(unique));
        tw=s['source']['twist_before_dish'];d=ds[tw-1];G0=set(G);yes=set(d['public_preferences']['love']);no=set(d['public_preferences']['dislike']);
        for m in own:
            if m['before_dish']<=tw:
                for f in m['dish_facts']:
                    if f['dish_id']==d['id']:(yes if f['eats'] else no).add(f['guest_id'])
        unknown=G0-yes-no;pr=np.array([1 if g in yes else 0 if g in no else (4-len(yes))/max(1,len(unknown)) for g in G]);w=np.array([-4,3,1.3,1.3,-1.2]);u=float(w@np.array(ev['old_belief'])@pr);v=float(w@np.array(ev['new_belief'])@pr);flips+=int(u*v<0 and min(abs(u),abs(v))>.1)
        for m in own:
            for c in m['conditions']:
                if c['snapshot_before_dish']>m['before_dish']:
                    g=o['roles'][c['role']];assert str(pub[m['before_dish']][g][c['field']])!=c['value'];forecast_misdirect+=1
    # Same structural knowledge at each step, not same identities. Verify even after all-different inference.
    assert all([x['candidates'] for x in tr]==[x['candidates'] for x in tracks[0]] for tr in tracks)
    assert all(max(t[i]['assignments'] for t in tracks)/min(t[i]['assignments'] for t in tracks)<=1.25 for i in range(D))
    assert max(facts)-min(facts)<=1
    assert all(tr[0]['candidates'][0]>1 and tr[0]['candidates'][1]>1 for tr in tracks)
    return dict(id=s['id'],players=p,guests=N,curve=s['source']['curve'],field=s['source']['twist_field'],twist_at=s['source']['twist_before_dish'],messages=len(s['messages']),candidate_schedule=tracks[0],max_assignment_ratio=max(max(t[i]['assignments'] for t in tracks)/min(t[i]['assignments'] for t in tracks) for i in range(D)),checks=p*D,forecast_clauses=forecast_misdirect,twist_changed_players=p,twist_flips=flips,twist_assignment_before=events[0]['before'],twist_assignment_after=events[0]['after'],useful_food_facts=facts)

if __name__=='__main__':
    schema=schema_for();cat=json.loads((R/'drama_catalog.json').read_text());print(json.dumps([validate(json.loads((R/e['path']).read_text()),schema) for e in cat],ensure_ascii=False))
