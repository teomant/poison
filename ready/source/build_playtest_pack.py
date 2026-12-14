"""Generate ready-to-play batches, with independently seeded contracts and controlled A/B variants."""
from generate_flexible import build,PROFILES,ROOT,write
from test_visual import sample
from build_letters import enrich,validate
import collections,json
BATCHES=[('main','4422H','carry',True,100),('balanced','4332H','carry',True,100),('short','3222W','carry',True,100),('long','5433H','carry',True,100),('mixed','4422M','carry',True,100),('cap','4422H','cap15',True,50),('reset','4422H','reset',True,50),('no_exclusive','4422H','carry',False,50)]

def separate(s):
    late=[set(d['eaters']) for d in s['dishes'] if d['stage']>=3]
    return all(any((o['roles']['patron'] in e)!=(o['roles']['main'] in e) for e in late) for o in s['orders'])

def build_pack():
    out=ROOT/'playtest';out.mkdir(exist_ok=True);cat=[];samples={};counts=collections.Counter();attempts=0
    for batch,profile,policy,exclusive,num in BATCHES:
        for i in range(num):
            n=2+i%5
            if batch in ('cap','reset','no_exclusive'):s,ix=samples[i];b=build(s,ix,profile,policy,'clear',exclusive,True)
            else:
                ix=1000+BATCHES.index((batch,profile,policy,exclusive,num))*num+i
                for attempt in range(100):
                    seed=400000+ix*113+attempt;s=enrich(sample(seed,n,4+(i%2)),ix);b=build(s,ix,profile,policy,'clear',exclusive,True);attempts+=1
                    if separate(b):break
                else:raise RuntimeError('late separation failed')
                validate(s)
                if batch=='main':samples[i]=(s,ix)
            assert separate(b);b['id']=f'{batch.upper()}-{n}-{i//5+1:02}';b['source']['profile']=profile;b['source']['batch']=batch
            write(out/(b['id']+'.json'),b);cat.append({'id':b['id'],'title':b['title'],'player_count':n,'path':f'playtest/{b["id"]}.json','schema_version':b['schema_version'],'batch':batch,'stage_lengths':b['rules']['stage_lengths'],'stage_slots':b['rules']['stage_slots'],'budget_policy':policy,'exclusive_rule':b['rules']['exclusive_rule']});counts[batch]+=1
        print(batch,counts[batch],flush=True)
    write(ROOT/'playtest_catalog.json',cat);print('Total',len(cat),'attempts',attempts)
if __name__=='__main__':build_pack()
