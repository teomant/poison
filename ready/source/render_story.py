"""Write the current pack's public narration and final motives from scenario data."""
from drama_content import MOTIVE
from generate_drama import desc

OPENINGS = (
    "За ширмой смолкает флейта. Распорядитель даёт знак подавать.",
    "В галерее зажигают фонари. Последний поклон открывает пир.",
    "В зал вносят подносы. Официальные приветствия уступают место тихим разговорам.",
)
PAUSES = (
    "Музыканты берут паузу. С галереи тянет прохладой.",
    "Служители поправляют фитили. На стол вновь ложится ровный свет.",
    "Распорядитель даёт залу минуту тишины перед очередной подачей.",
)
CHANGES = {
    "robe": "Гости, которым вручили церемониальные одежды, показываются в новых нарядах.",
    "item": "Распорядитель завершает вручение памятных даров. В руках гостей видны новые предметы.",
    "banner": "Служители разворачивают церемониальные знамёна. Над местами видны их новые цвета.",
    "seat": "Распорядитель объявляет новую рассадку. Гости занимают указанные места.",
}
REVEALS = {
    "hat": "Теперь хорошо видны головные уборы гостей.",
    "emblem": "Теперь можно разглядеть эмблемы гостей.",
    "jewel": "Теперь можно разглядеть украшения гостей.",
    "item": "Теперь видно, что гости держат в руках.",
    "banner": "Распорядитель открывает до сих пор скрытые знамёна.",
}
MOTIVES = (
    "{patron} намерен сохранить влияние в совете. {main} собирается оспорить полномочия нанимателя. {side1} и {side2} поддерживают соперника. {ally} остаётся на стороне нанимателя.",
    "{patron} помнит унижение на прошлой церемонии. За случившимся стоит {main}. {side1} и {side2} помогли сопернику. {ally} обещает нанимателю поддержку.",
    "{patron} опасается за договорённость о дворцовых назначениях. Главное препятствие для нанимателя — {main}. {side1} и {side2} укрепляют положение соперника. {ally} хранит данное нанимателю обещание.",
)


def public_event(scenario, event, names):
    kind = event["id"]
    changes = event["changes"]
    seed = scenario["source"]["seed"]
    if kind == "E1" and not changes:
        return OPENINGS[seed % len(OPENINGS)]
    if kind == "E3" and not changes:
        return PAUSES[seed % len(PAUSES)]
    if kind == "E4" and not changes:
        remaining = len(scenario["dishes"]) - event["before_dish"] + 1
        return f"Гонг возвещает последнюю часть пира. **Осталось подач: {remaining}.**"
    if not changes:
        return event["text"]

    field = changes[0]["field"]
    if kind == "E2":
        intro = CHANGES.get(field)
    elif kind.startswith("INFO-"):
        intro = REVEALS.get(field)
    elif kind == "E3" and field == "seat" and len(changes) == 2:
        intro = "Распорядитель просит двух гостей обменяться местами."
    else:
        intro = None
    if intro is None or any(change["field"] != field for change in changes):
        return event["text"]

    facts = [
        f"{names[change['guest_id']]} {desc(field, change['value'])}."
        for change in changes
    ]
    return f"{intro}\n\n**{' '.join(facts)}**"


def order_motive(order, names):
    roles = {role: names[guest] for role, guest in order["roles"].items()}
    for original, revised in zip(MOTIVE, MOTIVES, strict=True):
        if order["motivation"] == original.format(**roles):
            return revised.format(**roles)
    return order["motivation"]


def render_scenario(scenario):
    names = {guest["id"]: guest["name"] for guest in scenario["guests"]}
    for event in scenario["public_events"]:
        event["text"] = public_event(scenario, event, names)
    for order in scenario["orders"]:
        order["motivation"] = order_motive(order, names)
