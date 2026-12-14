"""Count distinguishable diner sets from public preferences and delivered private facts."""
import json,itertools,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];P=[set(x) for x in itertools.combinations('ABCDEF',4)];out=collections.defaultdict(collections.Counter)
for row in json.loads((R/'playtest_catalog.json').read_text()):
 s=json.loads((R/row['path']).read_text());
 for d in s['dishes']:
  b=[p for p in P if set(d['public_preferences']['love'])<=p and not set(d['public_preferences']['dislike'])&p];assert set(d['eaters']) in b
  for o in s['orders']:
   a=b[:];fcount=0
   for m in s['messages']:
    if m['actual_recipient']==o['id'] and m['before_dish']<=d['index']:
     for f in m['dish_facts']:
      if f['dish_id']==d['id']:
       a=[p for p in a if (f['guest_id'] in p)==f['eats']];fcount+=1
   assert set(d['eaters']) in a
   c=out[str(d['stage'])];c['player_dish_pairs']+=1;c['public_exact']+=len(b)==1;c['private_exact']+=len(a)==1;c['public_candidate_sum']+=len(b);c['private_candidate_sum']+=len(a);c['private_facts']+=fcount;c['private_facts_helpful']+=len(a)<len(b)
(R/'tests/food_information_report.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
