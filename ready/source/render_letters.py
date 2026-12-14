"""Write letters from validated conditions and food facts, using only public traits."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import copy
import json

from generate_drama import desc, future_desc, snapshot

LIB = Path(__file__).with_name("letter_templates.json")
PORTRAIT_FIELDS = ("robe", "banner", "item", "hat", "emblem", "jewel")
VISUAL_FIELDS = frozenset({"robe", "banner", "emblem"})
FORECAST_TOPICS = {
    "robe": "о наряде",
    "banner": "о знамени",
    "item": "о предмете в руках",
    "seat": "о месте за столом",
}
ROLE = {
    "patron": "твой наниматель",
    "main": "главная цель",
    "side1": "первая второстепенная цель",
    "side2": "вторая второстепенная цель",
    "ally": "мой союзник",
}
EARLY_ROLE = {
    "side1": "первая из двух второстепенных целей",
    "side2": "вторая из двух второстепенных целей",
    "ally": "мой союзник",
}


def library():
    return json.loads(LIB.read_text(encoding="utf-8"))


def joined(items):
    return ", ".join(items[:-1]) + " и " + items[-1] if len(items) > 1 else items[0]


@lru_cache(maxsize=1024)
def portrait_patterns(guest_traits):
    """Index the shortest conjunction for each distinct set of guests it describes."""
    guests = {guest: dict(traits) for guest, traits in guest_traits}
    patterns = {}
    for traits in guests.values():
        visible = [(field, traits[field]) for field in PORTRAIT_FIELDS if field in traits]
        for length in range(1, len(visible) + 1):
            for terms in combinations(visible, length):
                matches = frozenset(
                    guest for guest, public in guests.items()
                    if all(public.get(field) == value for field, value in terms)
                )
                if len(matches) == len(guests):
                    continue
                if matches not in patterns or length < len(patterns[matches]):
                    patterns[matches] = terms
    for guest, traits in guests.items():
        patterns.setdefault(frozenset([guest]), (("seat", traits["seat"]),))
    return patterns


def portrait_groups(public, guests):
    # A short cover may use a shared feature. A seat is used only if no
    # combination of visible appearance or possessions distinguishes a guest.
    key = tuple((guest, tuple(traits.items())) for guest, traits in public.items())
    wanted = frozenset(guests)
    candidates = [(matches, terms) for matches, terms in portrait_patterns(key).items() if matches <= wanted]
    remaining = wanted
    groups = []
    while remaining:
        matches, terms = min(
            ((matches, terms) for matches, terms in candidates if matches & remaining),
            key=lambda pair: (
                pair[1][0][0] == "seat",
                (len(pair[1]) + 1) / len(pair[0] & remaining),
                len(pair[1]),
            ),
        )
        groups.append((matches, terms))
        remaining -= matches
    assert frozenset().union(*(matches for matches, _ in groups)) == wanted
    return [terms for _, terms in groups]


def describe_group(groups, pronoun, describe):
    phrases = []
    for terms in groups:
        phrases.append(f"{pronoun}, кто {portrait_clause(terms, describe)}")
    return ", ".join(phrases[:-1]) + ", и " + phrases[-1] if len(phrases) > 1 else phrases[0]


def portrait_clause(terms, describe):
    return joined([describe(field, value, short=True) for field, value in terms])


def weight(groups):
    return sum(1 + len(terms) for terms in groups)


def time_label(at):
    return "перед первой подачей" if at == 1 else f"перед подачей №{at}"


def anonymous_roles(role, op, values, public, describe):
    groups = portrait_groups(public, values)
    if op == "ne":
        allowed = portrait_groups(public, set(public) - set(values))
        if weight(allowed) < weight(groups):
            op, groups = "eq", allowed
    if op == "eq":
        who = {
            "patron": "Меня",
            "main": "Того, ради кого я написал тебе",
            "side1": "Первую второстепенную цель",
            "side2": "Вторую второстепенную цель",
            "ally": "Моего союзника",
        }[role]
        return f"{who} ищи только среди {describe_group(groups, 'тех', describe)}."
    if role == "patron":
        return f"Не приписывай это письмо никому из {describe_group(groups, 'тех', describe)}."
    who = {
        "main": "Того, ради кого я послал письмо, не ищи среди",
        "side1": "Первой второстепенной цели нет среди",
        "side2": "Второй второстепенной цели нет среди",
        "ally": "Мой союзник не из",
    }[role]
    return f"{who} {describe_group(groups, 'тех', describe)}."


def named_roles(role, op, values, names):
    if op == "eq":
        name, = (names[guest] for guest in values)
        if role == "patron":
            return f"Меня зовут {name}."
        return f"{name} — {ROLE[role]}."
    excluded = joined([names[guest] for guest in values])
    if role == "patron":
        return f"Среди гостей по имени {excluded} меня нет."
    return f"В числе гостей по имени {excluded} нет {genitive(role)}."


def genitive(role):
    return {
        "main": "главной цели",
        "side1": "первой второстепенной цели",
        "side2": "второй второстепенной цели",
        "ally": "моего союзника",
    }[role]


def trait_role(role, field, op, value, future, anonymous, describe):
    attribute = describe(field, value, negative=op == "ne", future=future, short=anonymous)
    if anonymous:
        if role == "main":
            return f"Того, ради кого я взялся за кисть, ищи среди тех, кто {attribute}."
        if role == "patron":
            return f"Если хочешь узнать, кто оставил эту печать, ищи среди тех, кто {attribute}."
    who = (EARLY_ROLE if anonymous else ROLE)[role]
    return f"{who[0].upper() + who[1:]} — тот, кто {attribute}."


def order_passages(message, names, public, anonymous, describe):
    by_time = defaultdict(lambda: defaultdict(list))
    at = message["before_dish"]
    for condition in message["conditions"]:
        by_time[condition["snapshot_before_dish"]][
            condition["role"], condition["field"], condition["op"]
        ].append(condition["value"])

    passages = []
    for when, groups in by_time.items():
        time_context = ""
        needs_snapshot = when != at or any(field != "id" for _, field, _ in groups)
        if anonymous:
            needs_snapshot = True
        if needs_snapshot:
            if when > at:
                time_context = f"Взгляни на гостей {time_label(when)}."
            elif when < at:
                time_context = f"Вспомни, как выглядел стол {time_label(when)}."
            elif at == 1:
                time_context = "Пока не подано первое блюдо, запомни, как выглядит стол."
            else:
                time_context = f"Запомни гостей {time_label(when)}."
        sentences = []
        for (role, field, op), values in groups.items():
            if field == "id":
                line = anonymous_roles(role, op, values, public[when], describe) if anonymous else named_roles(role, op, values, names)
            else:
                value, = values
                line = trait_role(role, field, op, value, when > at, anonymous, describe)
            sentences.append(line)
        if time_context:
            sentences[0] = f"{time_context} {sentences[0]}"
        # Keep deductions about a different snapshot in one paragraph.
        passages.extend(sentences if when == at else [" ".join(sentences)])
    return passages


def table_passages(message, names, dishes, public, anonymous, describe):
    sentences = []
    at = message["before_dish"]
    for fact in message["dish_facts"]:
        dish = dishes[fact["dish_id"]]
        guest = fact["guest_id"]
        if anonymous:
            terms, = portrait_groups(public[at], [guest])
            who = f"Тот, кто {time_label(at)} {portrait_clause(terms, describe)}"
            meal = "первое блюдо" if dish["index"] == 1 else f"блюдо №{dish['index']}"
            action = f"попробует {meal}" if fact["eats"] else f"пропустит {meal}"
            sentences.append(f"{who}, {action}.")
        else:
            action = "попробует блюдо" if fact["eats"] else "оставит нетронутым блюдо"
            sentences.append(f"На подаче №{dish['index']} {names[guest]} {action} «{dish['name']}».")
    return sentences


def choose(templates, key, passages, earlier=0):
    digest = sha256(key.encode()).digest()
    index = (int.from_bytes(digest[:8], "big") + earlier) % len(templates)
    template = templates[index]
    assert template.count("{clues}") == 1 and "**" not in template
    return template.format(clues="\n\n".join(f"**{passage}**" for passage in passages))


def parts(s, m, public, describe):
    names = {guest["id"]: guest["name"] for guest in s["guests"]}
    dishes = {dish["id"]: dish for dish in s["dishes"]}
    at = m["before_dish"]
    stage = next(dish["stage"] for dish in s["dishes"] if dish["index"] == at)
    anonymous = stage == 1
    return stage, order_passages(m, names, public, anonymous, describe), table_passages(m, names, dishes, public, anonymous, describe)


def earlier_letters(s, message):
    current = message["before_dish"], message["id"]
    return [
        earlier for earlier in s["messages"]
        if earlier["actual_recipient"] == message["actual_recipient"]
        and earlier["order_id"] == message["order_id"]
        and (earlier["before_dish"], earlier["id"]) < current
    ]


def recalled_forecast(message, previous):
    last_delivery = max((letter["before_dish"] for letter in previous), default=0)
    forecasts = []
    for letter in previous:
        sent = letter["before_dish"]
        for condition in letter["conditions"]:
            when = condition["snapshot_before_dish"]
            if sent < when and last_delivery < when <= message["before_dish"]:
                forecasts.append((when, sent, condition["field"]))
    if forecasts:
        when, sent, field = min(forecasts)
        topic = FORECAST_TOPICS.get(field, "о примете")
        return (
            f"Разверни письмо, которое я прислал {time_label(sent)}. "
            f"Сверь строку {topic} с тем, что было видно {time_label(when)}."
        )
    return None


def render(s, m, templates=None, public=None, cues=None):
    templates = templates or library()

    def describe(field, value, *, negative=False, future=False, short=False):
        phrase = future_desc(field, value) if future and not negative else desc(field, value, negative)
        if short:
            phrase = phrase.replace("находится под ", "сидит под ")
        if cues is not None and field in VISUAL_FIELDS:
            cues[phrase] = {"phrase": phrase, "field": field, "value": value}
        return phrase

    stage, order, table = parts(s, m, public if public is not None else snapshot(s), describe)
    assert order or table
    style = templates["stages"][stage - 1]
    key = f"{s['id']}:{m['signature']}:{stage}"
    if m["order_id"] != m["actual_recipient"]:
        assert not order
        return choose(templates["foreign"], key + m["id"], table)
    previous = earlier_letters(s, m)
    stage_start = 1 + sum(s["rules"]["stage_lengths"][:stage - 1])
    this_stage = [letter for letter in previous if letter["before_dish"] >= stage_start]
    voice = templates.get("voices", {}).get(m["signature"])
    first = [voice[stage - 1] + " {clues}"] if voice and not this_stage else None
    paragraphs = []
    recall = recalled_forecast(m, previous)
    if recall:
        paragraphs.append(recall)
    if order:
        paragraphs.append(choose(first or style["order"], key + ":order", order, sum(bool(p["conditions"]) for p in this_stage)))
    if table:
        table_templates = first if not order and first else style["table"]
        paragraphs.append(choose(table_templates, key + ":table", table, sum(bool(p["dish_facts"]) for p in this_stage)))
    return "\n\n".join(paragraphs)


def render_messages(s, templates=None):
    templates = templates or library()
    public = snapshot(s)
    for message in s["messages"]:
        cues = {}
        message["text"] = render(s, message, templates, public, cues)
        if cues:
            message["visual_cues"] = list(cues.values())
        else:
            message.pop("visual_cues", None)


def compact(s):
    s = copy.deepcopy(s)
    dishes = {dish["id"]: dish for dish in s["dishes"]}
    messages = []
    seen = set()
    for message in sorted(s["messages"], key=lambda item: (item["before_dish"], item["id"])):
        facts = []
        for fact in message["dish_facts"]:
            dish = dishes[fact["dish_id"]]
            key = (message["actual_recipient"], fact["dish_id"], fact["guest_id"])
            if fact["guest_id"] not in dish["public_preferences"]["neutral"] or key in seen:
                continue
            seen.add(key)
            facts.append(fact)
        message["dish_facts"] = facts
        if message["conditions"] or facts:
            messages.append(message)
    s["messages"] = messages
    render_messages(s)
    s["source"]["letter_renderer"] = "compact_templates_v1"
    s["rules"]["letter_schedule"] = "compact_templates_v1"
    return s
