"""Current pack: 200 independent scenarios, 6 information patterns, no need to trade letters.
Use --regenerate to create fresh logical seeds instead of reusing the checked base catalog.
"""
import argparse, collections, copy, json
import numpy as np
from generate_drama import R, CURVES, PROFILES, generate, dump, snapshot
from validate_drama import validate, schema_for, belief_track
from information_profiles import variant, check, MIXED
from render_letters import compact, render, library
from render_story import render_scenario
import simulate_drama as sim

PATTERNS=[('sparse','rich',None),('medium','medium',None),('rich','sparse',None), *[(None,None,m) for m in MIXED]]
def test(base,raw,s,schema):
    # Check full uncompressed logic, then prove the compact messages preserve information.
    iv=check(raw,base,schema); A,o,L,slots,B,P=sim.data(raw); A2,o2,L2,slots2,B2,P2=sim.data(s)
    assert np.array_equal(A,A2) and np.array_equal(o,o2) and L==L2 and slots==slots2
    assert np.array_equal(B,B2) and np.array_equal(P,P2)
    assert raw['orders']==s['orders'] and raw['public_events']==s['public_events']
    assert raw['dishes']==s['dishes']
    public=snapshot(s);templates=library();names=[g['name'] for g in s['guests']]
    for m in s['messages']:
        cues={}
        assert m['text']==render(s,m,templates,public,cues)
        assert m.get('visual_cues',[])==list(cues.values())
        assert m['text'].count('**')>=2 and m['text'].count('**')%2==0
        if m['before_dish']<=s['rules']['stage_lengths'][0]:
            assert not any(name in m['text'] for name in names), (s['id'],m['id'])
        for c in m['conditions']:
            if c['snapshot_before_dish']>m['before_dish']:
                assert f'№{c["snapshot_before_dish"]}' in m['text'], (s['id'],m['id'])
    counts=[];gaps=[]
    for o in s['orders']:
        ms=[m for m in s['messages'] if m['actual_recipient']==o['id']]; counts.append(len(ms));times=sorted({1,len(s['dishes']),*[m['before_dish'] for m in ms]});gaps.append(max(np.diff(times)))
    assert max(counts)-min(counts)<=2
    assert max(gaps)<=4
    # Schema check on the output, not just on its source.
    import jsonschema
    jsonschema.validate(s,schema)
    return dict(id=s['id'],players=s['player_count'],curve=s['source']['curve'],pattern=s['source']['public_level']+'/'+s['source']['private_level'],letters_before=len(raw['messages']),letters_after=len(s['messages']),letters_per_player=counts,max_gap=int(max(gaps)),role_and_food_beliefs_equal=True,public_food_entropy=iv['pub_entropy'],private_food_entropy=iv['private_entropy'],exact_private=iv['exact_private'],exact_public=iv['exact_public'],dishes=iv['dishes'])

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--regenerate',action='store_true');pa.add_argument('--seed',type=int,default=41000);pa.add_argument('--per-curve',type=int,default=10);args=pa.parse_args();schema=schema_for();cat=[];report=[];previous={e['id']:e for e in json.loads((R/'drama_catalog.json').read_text())}
    for p in PROFILES:
        for ci,curve in enumerate(CURVES):
            for i in range(args.per_curve):
                sid=f'DR-{p}-{ci+1}-{i+1:03}'
                if args.regenerate:
                    for attempt in range(100):
                        try:base=generate(p,curve,i,args.seed+p*100000+ci*10000+i*100+attempt);validate(base,schema);break
                        except (AssertionError,RuntimeError,ValueError,KeyError):
                            if attempt==99:raise
                else:base=json.loads((R/previous[sid]['path']).read_text());validate(base,schema)
                public,private,mixed=PATTERNS[(i+ci+(p-2))%len(PATTERNS)];raw=variant(base,public,private,mixed)
                s=copy.deepcopy(raw);s['id']='C-'+raw['id'];s=compact(s);rec=test(base,raw,s,schema);render_scenario(s);path=R/'current_playtest'/(s['id']+'.json');dump(path,s);report.append(rec);cat.append(dict(id=s['id'],title=s['title'],player_count=p,guest_count=s['guest_count'],path='current_playtest/'+path.name,schema_version=s['schema_version'],curve=curve,public_level=s['source']['public_level'],private_level=s['source']['private_level'],stage_lengths=s['rules']['stage_lengths'],stage_slots=s['rules']['stage_slots']))
            print(p,curve,'OK',flush=True)
    dump(R/'current_catalog.json',cat);dump(R/'tests'/'compact_validation.json',report)
    print('scenarios',len(cat),'letters',sum(x['letters_before'] for x in report),'->',sum(x['letters_after'] for x in report),flush=True)
if __name__=='__main__':main()
