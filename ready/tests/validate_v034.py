import json,sys,itertools,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'source'))
from revise_letters_v034 import expected_steps,snapshots,ROLES
from jsonschema import Draft202012Validator
schema=json.loads((R/'scenario.schema.json').read_text()); manifest=json.loads((R/'assets/manifest.json').read_text())['layers']; catalog=json.loads((R/(sys.argv[1] if len(sys.argv)>1 else 'playtest_catalog.json')).read_text());counts=collections.Counter(); report=collections.Counter()
validator=Draft202012Validator(schema)
assert len({c['id'] for c in catalog})==len(catalog)
for c in catalog:
 s=json.loads((R/c['path']).read_text());validator.validate(s);assert s['id']==c['id'] and s['player_count']==c['player_count']; counts[s['player_count']]+=1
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
 assert all(1<=d['auction_slots']<=min(3,s['player_count']) for d in ds.values());assert all(d.get('exclusive_allowed',False)==(d['auction_slots']==2 and s['rules']['exclusive_rule']=='two_separate_bids_one_effect') for d in ds.values())
 report['late_separating_orders']+=sum(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']>=3) for o in s['orders']);assert all(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']>=3) for o in s['orders'])
 report['late_offensive_orders']+=sum(any(o['roles']['main'] in d['eaters'] and o['roles']['patron'] not in d['eaters'] for d in ds.values() if d['stage']>=3) for o in s['orders'])
 report['final_separating_orders']+=sum(any((o['roles']['patron'] in d['eaters'])!=(o['roles']['main'] in d['eaters']) for d in ds.values() if d['stage']==4) for o in s['orders'])
 orders={o['id']:o for o in s['orders']};assert len(orders)==s['player_count'];assert len({o['signature'] for o in orders.values()})==len(orders)
 for role in ('patron','main'): assert len({o['roles'][role] for o in orders.values()})==len(orders)
 for o in orders.values():assert set(o['roles'])==set(ROLES) and len(set(o['roles'].values()))==5 and set(o['roles'].values())<=G
 acc={pid:list(itertools.permutations(sorted(G),5)) for pid in orders};ms=s['messages'];assert len({m['id'] for m in ms})==len(ms)
 st,schedule=expected_steps(lengths);expected=(6,)*5;exact_public=exact_private=0;food_by_player=collections.Counter();cluecounts=collections.Counter()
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
   assert m['text'].count('**')%2==0
   if m['conditions'] or m['dish_facts']:assert '**' in m['text']
   if m['actual_recipient']==m['order_id']:
    pid=m['order_id']
    for q in m['conditions']:
     rolei=ROLES.index(q['role']);field=q['field'];value=q['value'];op=q['op']
     acc[pid]=[a for a in acc[pid] if ((a[rolei] if field=='id' else public[a[rolei]][field])==value)==(op=='eq')]
     cluecounts[pid,q['role']]+=1
     report['visual_predicates']+=field!='id'
   else:assert not m['conditions']
   food_by_player[m['actual_recipient']]+=len(m['dish_facts'])
  expected=schedule.get(at,expected)
  neutral=set(p['neutral']);choices=[set(x)|p['love'] for x in itertools.combinations(neutral,4-len(p['love']))]
  exact_public+=len(choices)==1
  for pid,o in orders.items():
   if at in starts:assert any(m['actual_recipient']==pid==m['order_id'] and m['before_dish']==at for m in ms)
   truth=tuple(o['roles'][k] for k in ROLES);assert truth in acc[pid],(s['id'],pid,at)
   candidates=tuple(len({a[i] for a in acc[pid]}) for i in range(5));assert candidates==expected,(s['id'],pid,at,candidates,expected)
   report['order_auction_checkpoints']+=1
   fs=[f for m in ms if m['actual_recipient']==pid and m['before_dish']==at for f in m['dish_facts']];valid=[a for a in choices if all((f['guest_id'] in a)==f['eats'] for f in fs)];assert eat in valid
   report['food_player_checkpoints']+=1;report['food_public_exact']+=len(choices)==1;report['food_private_exact']+=len(valid)==1
   # Same number of possible food compositions for every recipient before this auction.
   if pid==next(iter(orders)):base_count=len(valid)
   else:assert len(valid)==base_count,(s['id'],at,pid)
  if at==starts[-1]:report['final_resolvable']+=len(orders)
 for pid in orders:
  assert 12<=sum(m['actual_recipient']==pid for m in ms)<=15
  assert sum(m['actual_recipient']==pid and m['order_id']!=pid for m in ms)==1
  assert food_by_player[pid]==5
  assert all(cluecounts[pid,role]>=3 for role in ROLES)
 assert s['timeline']==[{'type':'briefing'}]+[{'type':t,'dish_id':d['id']} for d in s['dishes'] for t in ('before','after')]+[{'type':'final'}];assert s['rules']['starting_money']+4*s['rules']['stage_income']==140 and s['rules']['death_threshold']==2;assert s['rules']['carry_limit']==({'reset':0,'cap15':15}.get(s['rules']['budget_policy']))
 report.update({'scenarios':1,'dishes':len(ds),'letters':len(ms),'events':len(s['public_events']),'orders':len(orders)})
report=dict(report);report['by_player_count']=dict(counts);report['human_playtest']=False;report['text_semantics_manually_verified']=False;report['version']='0.3.4';report['role_order']=list(ROLES);report['scope']='Own delivered messages, all five distinct roles, public snapshot at every auction; foreign letters contain no role predicates.'
(R/'tests'/('report_'+Path(sys.argv[1]).stem+'.json' if len(sys.argv)>1 else 'report_v034.json')).write_text(json.dumps(report,indent=2));print(report)
