import json,sys,itertools,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'source'))
from test_visual import infer,ROLES
from jsonschema import validate as schema_validate
schema=json.loads((R/'scenario.schema.json').read_text()); manifest=json.loads((R/'assets/manifest.json').read_text())['layers']; catalog=json.loads((R/(sys.argv[1] if len(sys.argv)>1 else 'playtest_catalog.json')).read_text());counts=collections.Counter(); report=collections.Counter()
assert len({c['id'] for c in catalog})==len(catalog)
for c in catalog:
 s=json.loads((R/c['path']).read_text());schema_validate(s,schema);assert s['id']==c['id'] and s['player_count']==c['player_count']; counts[s['player_count']]+=1
 gs={g['id']:g for g in s['guests']};G=set(gs); assert len(G)==6; ds={d['id']:d for d in s['dishes']}; assert len(ds)==sum(s['rules']['stage_lengths']); foods={f['id'] for f in s['food_catalog']}; assert len(foods)==len(ds)+4; assert len({d['food_id'] for d in ds.values()})==len(ds)
 full={k:v['public_initial']|v['hidden_initial'] for k,v in gs.items()}; public={k:dict(v['public_initial']) for k,v in gs.items()}
 for k,g in gs.items():
  assert set(g['preferences'])==foods; assert (R/'assets'/manifest['face'][g['portrait_key']]).is_file()
  for f,v in full[k].items():
   if f!='seat':assert (R/'assets'/manifest[f][v]).is_file()
 lengths=s['rules']['stage_lengths'];slots=s['rules']['stage_slots'];starts=[1+sum(lengths[:i]) for i in range(4)];assert sum(lengths)==len(ds) and sum(slots)==sum(d['auction_slots'] for d in ds.values())
 for stage in range(1,5):
  dd=[d for d in ds.values() if d['stage']==stage];assert len(dd)==lengths[stage-1] and sum(d['auction_slots'] for d in dd)==slots[stage-1]; cts=collections.Counter(g for d in dd for g in d['eaters']);assert max(cts.get(g,0) for g in G)-min(cts.get(g,0) for g in G)<=1
 total=collections.Counter(g for d in ds.values() for g in d['eaters']);assert sum(total.values())==len(ds)*4 and max(total.values())-min(total.values())<=1
 assert len({tuple(sorted(d['eaters'])) for d in ds.values()})==len(ds)
 assert all(1<=d['auction_slots']<=min(3,s['player_count']) for d in ds.values());assert all(d.get('exclusive_allowed',False)==(d['auction_slots']==2 and s['rules']['exclusive_rule']=='one_effect') for d in ds.values())
 report['late_separating_orders']+=sum(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']>=3) for o in s['orders']);assert all(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']>=3) for o in s['orders'])
 report['late_offensive_orders']+=sum(any(o['roles']['main'] in d['eaters'] and o['roles']['patron'] not in d['eaters'] for d in ds.values() if d['stage']>=3) for o in s['orders'])
 report['final_separating_orders']+=sum(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']==4) for o in s['orders'])
 orders={o['id']:o for o in s['orders']};assert len(orders)==s['player_count'];assert len({o['signature'] for o in orders.values()})==len(orders)
 for role in ('patron','main'): assert len({o['roles'][role] for o in orders.values()})==len(orders)
 for o in orders.values():assert set(o['roles'])==set(ROLES) and len(set(o['roles'].values()))==5 and set(o['roles'].values())<=G
 acc=collections.defaultdict(list);ms=s['messages'];assert len({m['id'] for m in ms})==len(ms)
 for d in s['dishes']:
  at=d['index']; eat=set(d['eaters']);assert len(eat)==4 and eat<=G; p={k:set(v) for k,v in d['public_preferences'].items()};assert set.union(*p.values())==G and sum(map(len,p.values()))==6 and p['love']<=eat and not p['dislike']&eat;assert all(gs[g]['preferences'][d['food_id']]==k for k,v in p.items() for g in v)
  for e in s['public_events']:
   if e['before_dish']==at:
    for ch in e['changes']:public[ch['guest_id']][ch['field']]=ch['value']
  for m in ms:
   if m['before_dish']!=at:continue
   o=orders[m['order_id']];assert m['signature']==o['signature'] and m['actual_recipient'] in orders
   for q in m['conditions']:
    field=q['field'];assert q['snapshot_before_dish']==at;assert field=='id' or all(field in v for v in public.values());g=o['roles'][q['role']];assert ((g if field=='id' else public[g][field])==q['value'])==(q['op']=='eq');report['predicates']+=1
   for f in m['dish_facts']:assert f['dish_id']==d['id'] and f['eats']==(f['guest_id'] in eat) and f['guest_id'] in p['neutral'];report['food_facts']+=1
   if m['actual_recipient']==m['order_id']:acc[m['order_id']]+=m['conditions']
  if at in starts:
   for pid,o in orders.items():
    assert any(m['actual_recipient']==pid==m['order_id'] and m['before_dish']==at for m in ms)
    candidates=infer(full,acc[pid]);assert all(v in candidates[k] for k,v in o['roles'].items());assert len(candidates['main'])==[4,2,1,1][starts.index(at)];assert len(candidates['patron'])==4 if at==1 else True
    if at==starts[-1]:assert len(candidates['patron'])==1;report['final_resolvable']+=1
 for pid in orders:assert sum(m['actual_recipient']==pid for m in ms)==7;assert sum(m['actual_recipient']==pid and m['order_id']!=pid for m in ms)==1
 assert s['timeline']==[{'type':'briefing'}]+[{'type':t,'dish_id':d['id']} for d in s['dishes'] for t in ('before','after')]+[{'type':'final'}];assert s['rules']['starting_money']+4*s['rules']['stage_income']==140 and s['rules']['death_threshold']==2;assert s['rules']['carry_limit']==({'reset':0,'cap15':15}.get(s['rules']['budget_policy']))
 report.update({'scenarios':1,'dishes':len(ds),'letters':len(ms),'events':len(s['public_events']),'orders':len(orders)})
report=dict(report);report['by_player_count']=dict(counts);report['human_playtest']=False;report['text_semantics_manually_verified']=False
(R/'tests'/('report_'+Path(sys.argv[1]).stem+'.json' if len(sys.argv)>1 else 'report_playtest.json')).write_text(json.dumps(report,indent=2));print(report)
