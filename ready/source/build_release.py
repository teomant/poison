"""Curate the release and add presentation cues to the checked scenario data."""
import json, copy
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random
import jsonschema
from generate_drama import ROLES, snapshot
from render_letters import library, render
from validate_drama import belief_track

R=Path(__file__).resolve().parents[1]
INCOME_PROFILES = {'equal': [35, 35, 35, 35], 'front': [50, 40, 30, 20]}
MANIFEST_FIELDS = {'id', 'title', 'prologue', 'twist_field', 'income_profile', 'early_known_role'}

def load(p):return json.loads(p.read_text())
def dump(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')

def apply_early_role(base, scenario, role):
    public = snapshot(base)
    templates = library()
    role_index = ROLES.index(role)
    before = [belief_track(base, order, public)[0] for order in base['orders']]
    for order in scenario['orders']:
        own = [message for message in scenario['messages'] if message['actual_recipient'] == order['id'] == message['order_id']]
        first = min(own, key=lambda message: (message['before_dish'], message['id']))
        assert first['before_dish'] == 1, (scenario['id'], order['id'])
        first['conditions'].append(dict(role=role, field='id', op='eq', value=order['roles'][role], snapshot_before_dish=1))
        cues = {}
        first['text'] = render(scenario, first, templates, public, cues)
        assert not any(guest['name'] in first['text'] for guest in scenario['guests']), scenario['id']
        if cues:
            first['visual_cues'] = list(cues.values())
        else:
            first.pop('visual_cues', None)

    after = [belief_track(scenario, order, public)[0] for order in scenario['orders']]
    for old, new in zip(before, after):
        assert old[0]['candidates'][role_index] > 1 and new[0]['candidates'][role_index] == 1, scenario['id']
        assert new[0]['candidates'][0] > 1 and new[0]['candidates'][1] > 1, scenario['id']
        assert all(n['assignments'] <= o['assignments'] for o, n in zip(old, new)), scenario['id']
    for steps in zip(*after):
        counts = [step['assignments'] for step in steps]
        assert max(counts) / min(counts) <= 1.25, scenario['id']
        assert all(step['candidates'] == steps[0]['candidates'] for step in steps), scenario['id']


def add_dish_interest(scenario):
    """Split undecided guests using a soft cue with full support for both outcomes."""
    guests = {guest['id']: guest for guest in scenario['guests']}
    for dish in scenario['dishes']:
        preferences = dish['public_preferences']
        if 'interested' not in preferences:
            undecided = sorted(preferences['neutral'])
            eaters = set(dish['eaters'])
            groups = list(combinations(undecided, len(undecided) // 2))
            # Each interested diner doubles the weight. Every group remains possible.
            weights = [2 ** len(eaters.intersection(group)) for group in groups]
            seed = f"dish-interest:{scenario['id']}:{dish['id']}"
            interested, = Random(seed).choices(groups, weights=weights)
            preferences['interested'] = list(interested)
            preferences['neutral'] = [guest for guest in undecided if guest not in interested]
        categories = {guest: category for category, ids in preferences.items() for guest in ids}
        assert categories.keys() == guests.keys()
        assert sum(map(len, preferences.values())) == len(guests)
        for guest, category in categories.items():
            guests[guest]['preferences'][dish['food_id']] = category


def build_scenario(base, manifest, eligible, schema):
    if manifest.keys() - MANIFEST_FIELDS:
        raise ValueError(f"Unexpected release fields for {base['id']}: {manifest.keys() - MANIFEST_FIELDS}")
    assert manifest['twist_field'] == base['source']['twist_field']
    scenario = copy.deepcopy(base)
    scenario.update(title=manifest['title'], prologue=manifest['prologue'])
    profile = manifest.get('income_profile')
    role = manifest.get('early_known_role')
    allowed = {'title', 'prologue'}
    if 'income_profile' in manifest:
        if profile not in INCOME_PROFILES:
            raise ValueError(f"Invalid income profile for {base['id']}: {profile}")
        income = INCOME_PROFILES[profile]
        assert len(income) == scenario['stage_count'] and sum(income) == 140
        assert scenario['rules']['starting_money'] == 0 and scenario['rules']['budget_policy'] == 'carry'
        assert scenario['rules']['carry_limit'] is None
        scenario['rules']['stage_income_by_stage'] = list(income)
        assert {key: value for key, value in scenario['rules'].items() if key != 'stage_income_by_stage'} == base['rules']
        allowed.add('rules')
    if 'early_known_role' in manifest:
        if role not in {'side1', 'side2', 'ally'} or eligible.get(base['id']) != role:
            raise ValueError(f"Unverified early role for {base['id']}: {role}")
        apply_early_role(base, scenario, role)
        allowed.add('messages')
    assert {key: value for key, value in scenario.items() if key not in allowed} == {
        key: value for key, value in base.items() if key not in allowed
    }
    add_dish_interest(scenario)
    scenario.pop('data_revision', None)
    revision = sha256(json.dumps(scenario, sort_keys=True).encode()).hexdigest()[:12]
    scenario['data_revision'] = f'v044-{revision}'
    jsonschema.validate(scenario, schema)
    return scenario


def write_scenario_guide(release):
    lines = [
        '# Сценарии Пира четырёх печатей',
        '',
        f'В игровом каталоге {len(release)} сценариев. На каждом устройстве введите один и тот же код.',
    ]
    for players in sorted({entry['player_count'] for entry in release}):
        who = 'игрока' if 2 <= players <= 4 else 'игроков'
        lines += ['', f'## {players} {who}']
        for entry in release:
            if entry['player_count'] == players:
                lines += ['', f"### {entry['title']}", '', f"`{entry['id']}`", '', entry['prologue']]
    (R.parent / 'SCENARIOS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

def main():
    catalog=load(R/'current_catalog.json'); by_id={x['id']:x for x in catalog}; manifest=load(R/'source/release_manifest.json'); schema=load(R/'scenario.schema.json'); release=[]; pending=[]
    eligible = {entry['id']: entry['role'] for entry in load(R/'tests/early_activity_v044/eligible.json')}
    assert len(manifest)==len({m['id'] for m in manifest})==len({m['title'] for m in manifest})
    for m in manifest:
        old = by_id[m['id']]
        new = build_scenario(load(R/old['path']), m, eligible, schema)
        path = 'release_playtest/'+new['id']+'.json'
        entry = {**old, 'title': new['title'], 'prologue': new['prologue'], 'path': path}
        if 'data_revision' in new:
            entry['data_revision'] = new['data_revision']
        release.append(entry)
        pending.append((R/path, new))
    for p in range(2,7):
        group=[x for x in release if x['player_count']==p];assert group;assert len({x['curve'] for x in group})==4;assert len({x['public_level'] for x in group})==6;assert len({m['twist_field'] for m in manifest if m['id'] in {x['id'] for x in group}})==4
    for path,s in pending:dump(path,s)
    dump(R/'release_catalog.json',release)
    write_scenario_guide(release)
    print('release:',len(release),'scenarios;',sum('income_profile' in entry or 'early_known_role' in entry for entry in manifest),'early-play variants; schema valid')
if __name__=='__main__':main()
