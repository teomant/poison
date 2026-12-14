"""Check the served Pages artifact with Firefox and Selenium."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlencode

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.support.ui import Select, WebDriverWait

READY = Path(__file__).resolve().parents[1]


def load_scenarios():
    catalog = json.loads((READY / "release_catalog.json").read_text(encoding="utf-8"))
    scenarios = [
        json.loads((READY / entry["path"]).read_text(encoding="utf-8"))
        for entry in catalog
    ]
    # The first four table sizes can cover the four public twist features.
    fields = ("item", "robe", "banner", "seat", "item")
    return [
        next(s for s in scenarios if s["player_count"] == count and s["source"]["twist_field"] == field)
        for count, field in enumerate(fields, start=2)
    ]


def by_id(driver, id_):
    return driver.find_element(By.ID, id_)


def wait_for(driver, check):
    return WebDriverWait(driver, 10).until(check)


def is_visible(driver, id_):
    return by_id(driver, id_).is_displayed()


def text(driver, selector):
    return driver.execute_script(
        "return document.querySelector(arguments[0])?.textContent ?? ''", selector
    )


def click(driver, id_):
    by_id(driver, id_).click()


def select_player(driver, number):
    driver.find_element(By.CSS_SELECTOR, ".screen-choice label:last-child").click()
    Select(by_id(driver, "player-number")).select_by_value(str(number))
    assert by_id(driver, "player-number").get_attribute("value") == str(number)


def assert_no_overflow(driver):
    assert driver.execute_script("return document.documentElement.scrollWidth <= innerWidth")


def assert_guest_layout(driver, guest_count):
    layout = driver.execute_script("""
        const cards = [...document.querySelectorAll('.guest')];
        const rows = new Map();
        for (const card of cards) {
            const row = card.getBoundingClientRect().top;
            rows.set(row, (rows.get(row) ?? 0) + 1);
        }
        return {
            width: innerWidth,
            rows: [...rows.values()],
            height: cards[0].querySelector('.portrait').getBoundingClientRect().height,
            badges: cards.map(card => Number(card.querySelector('.guest-number').textContent)),
            seats: cards.map(card => card.querySelector('.guest-seat').textContent),
            seatsBelowPortraits: cards.every(card => {
                const seat = card.querySelector('.guest-seat').getBoundingClientRect();
                const portrait = card.querySelector('.portrait').getBoundingClientRect();
                return seat.height > 0 && seat.top >= portrait.bottom && seat.right <= card.getBoundingClientRect().right;
            }),
            tagsFit: cards.every(card => [...card.querySelectorAll('.guest-tags > span')].every(tag =>
                tag.getBoundingClientRect().right <= card.getBoundingClientRect().right && tag.scrollWidth <= tag.clientWidth
            )),
            visibleTraits: cards.every(card => [...card.querySelectorAll('.trait')].every(
                trait => trait.getBoundingClientRect().height > 0 && !trait.closest('details:not([open])')
            )),
        };
    """)
    columns = (guest_count + 1) // 2 if layout["width"] >= 736 else 2
    assert layout["rows"] == [columns] * (guest_count // columns), layout
    assert layout["height"] >= 85, layout
    assert layout["visibleTraits"], layout
    assert layout["seatsBelowPortraits"], layout
    assert layout["tagsFit"], layout
    assert sorted(layout["badges"]) == list(range(1, guest_count + 1))
    assert layout["seats"] == [f"Место {i}" for i in range(1, guest_count + 1)]


def assert_view(driver, scenario, step, player):
    node = scenario["timeline"][step]
    current = next((dish for dish in scenario["dishes"] if dish["id"] == node.get("dish_id")), None)
    final = node["type"] == "final"
    visible = len(scenario["dishes"]) if final else current["index"] if current else 0
    assert by_id(driver, "step-status").text == f"Шаг {step + 1} из {len(scenario['timeline'])}"
    assert_no_overflow(driver)
    assert bool(text(driver, ".order-grid")) == final

    guests = {guest["id"]: dict(guest["public_initial"]) for guest in scenario["guests"]}
    numbers = {guest["id"]: number for number, guest in enumerate(scenario["guests"], 1)}
    events = [event for event in scenario["public_events"] if event["before_dish"] <= visible]
    summaries = []
    for event in events:
        lines = []
        for change in event["changes"]:
            guest, field, after = change["guest_id"], change["field"], change["value"]
            before = guests[guest].get(field)
            guests[guest][field] = after
            if before != after:
                to_label = f"№ {after}" if field == "seat" else after
                from_label = f"№ {before}" if field == "seat" else before
                lines.append([f"Гость № {numbers[guest]}", f"Открылось · {to_label}" if before is None else f"{from_label} → {to_label}"])
        summaries.append((event["before_dish"], lines))
    cards = driver.execute_script("""
        return [...document.querySelectorAll('.guest')].map(card => ({
            id: card.dataset.guest,
            number: Number(card.querySelector('.guest-number').textContent),
            seat: card.querySelector('.guest-seat').textContent,
            traits: Object.fromEntries([...card.querySelectorAll('.trait')].map(trait => [
                trait.dataset.trait, trait.querySelector('dd').textContent
            ])),
            swatches: Object.fromEntries([...card.querySelectorAll('.trait-swatch')].map(swatch => [
                swatch.closest('.trait').dataset.trait, swatch.style.backgroundColor.match(/[0-9]+/g).map(Number)
            ])),
            layers: [...card.querySelectorAll('.portrait img')].map(img => img.dataset.layer),
            preference: card.querySelector('[data-preference]')?.dataset.preference ?? null
        }));
    """)
    assert [card["id"] for card in cards] == sorted(guests, key=lambda id_: guests[id_]["seat"])
    expected_markers = {
        id_: category for category, ids in current["public_preferences"].items() for id_ in ids
    } if node["type"] == "before" else {}
    colors = json.loads((READY / "assets/manifest.json").read_text(encoding="utf-8"))["swatches"]
    for card in cards:
        assert card["number"] == numbers[card["id"]]
        assert card["preference"] == expected_markers.get(card["id"])
        traits = guests[card["id"]]
        assert card["seat"] == f"Место {traits['seat']}"
        assert card["traits"] == {
            key: "без убора" if key == "hat" and value == "без головного убора" else str(value)
            for key, value in traits.items() if key != "seat"
        }
        expected_swatches = {}
        for key, palette in colors.items():
            color = palette.get(traits.get(key))
            if color:
                expected_swatches[key] = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
        assert card["swatches"] == expected_swatches
        assert set(card["layers"]) == {"face", *traits.keys()} - {"seat"}
        if "emblem" in traits:
            assert card["layers"][0] == "emblem"
    shown = driver.execute_script("""
        return [...document.querySelectorAll('.event-list > li')].map(event => ({
            label: event.querySelector('.eyebrow').textContent,
            changes: [...event.querySelectorAll('.event-change')].map(row => [
                row.querySelector('strong').textContent,
                row.querySelector('.event-change-values').textContent
            ])
        }));
    """)
    assert shown == [
        {"label": f"Перед подачей № {at}", "changes": lines}
        for at, lines in sorted(summaries, key=lambda event: -event[0])
    ]

    served = visible - (node["type"] == "before")
    history = driver.execute_script("""
        return [...document.querySelectorAll('.history-list > li')].map(item => ({
            dish: item.querySelector('strong').textContent,
            diners: [...item.querySelectorAll('.history-diners li')].map(guest => Number(guest.textContent))
        }));
    """)
    assert history == [
        {"dish": f"{dish['index']}. {dish['name']}", "diners": sorted(numbers[guest] for guest in dish["eaters"])}
        for dish in reversed(scenario["dishes"][:served])
    ]
    income = scenario["rules"].get("stage_income_by_stage", [scenario["rules"]["stage_income"]] * scenario["stage_count"])
    if node["type"] == "briefing":
        assert " / ".join(map(str, income)) in driver.find_element(By.CSS_SELECTOR, ".income-schedule").get_attribute("textContent")
    start = current and node["type"] == "before" and current["index"] == 1 + sum(scenario["rules"]["stage_lengths"][:current["stage"] - 1])
    notices = driver.find_elements(By.CSS_SELECTOR, ".stage-notice")
    assert len(notices) == bool(start)
    if start:
        assert f"{income[current['stage'] - 1]} монет" in notices[0].get_attribute("textContent")
    if final:
        assert [int(role.get_attribute("textContent").split()[1]) for role in driver.find_elements(By.CSS_SELECTOR, ".order-grid dd")] == [
            numbers[order["roles"][role]] for order in scenario["orders"] for role in ("patron", "main", "side1", "side2", "ally")
        ]
        assert driver.find_element(By.CSS_SELECTOR, '.phase-panel a[href$="#score-example"]')
    if current:
        assert text(driver, ".course-panel h2") == current["name"]
        if node["type"] == "before":
            assert not text(driver, ".eaters")
            known = len(current["public_preferences"]["love"])
            unknown = len(guests) - known - len(current["public_preferences"]["dislike"])
            total = scenario["rules"]["known_eater_count"]
            assert f"Известны едоки: {known} из {total}." in text(driver, ".course-forecast")
            if known < total:
                assert f"Ещё попробуют: {total - known} из {unknown} гостей" in text(driver, ".course-forecast")
            assert len(driver.find_elements(By.CSS_SELECTOR, ".slot-markers i")) == current["auction_slots"]
            labels = {"love": "Любит", "interested": "Заинтересован", "neutral": "Безразличен", "dislike": "Не любит"}
            for category, ids in current["public_preferences"].items():
                assert text(driver, f".preference.{category} dt").endswith(labels[category])
                assert [int(number) for number in re.findall(r"№ (\d+)", text(driver, f".preference.{category} dd"))] == [numbers[guest] for guest in ids]
        else:
            assert [int(number) for number in re.findall(r"№ (\d+)", text(driver, ".eaters"))] == [numbers[guest] for guest in current["eaters"]]
    for future in scenario["dishes"][visible:]:
        assert future["name"] not in text(driver, "#feast-panel")

    letters = driver.find_elements(By.CSS_SELECTOR, ".letter")
    if player is None:
        assert not letters
        assert not text(driver, "#letters-panel")
        assert not is_visible(driver, "game-tabs")
        return
    expected = [
        message for message in scenario["messages"]
        if message["actual_recipient"] == f"P{player}" and message["before_dish"] <= visible
    ][::-1]
    assert is_visible(driver, "game-tabs")
    assert len(letters) == len(expected)
    for letter, message in zip(letters, expected):
        if message["before_dish"] <= scenario["rules"]["stage_lengths"][0]:
            body = letter.get_attribute("textContent")
            assert all(guest["name"] not in body for guest in scenario["guests"])
        if message["before_dish"] == 1:
            assert letter.find_element(By.TAG_NAME, "h3").get_attribute("textContent") == "Начало пира"
        assert len(letter.find_elements(By.CSS_SELECTOR, ".prose > p")) == len(message["text"].split("\n\n"))
        bold = [element.get_attribute("textContent") for element in letter.find_elements(By.TAG_NAME, "strong")]
        assert bold == re.findall(r"\*\*([^*]+)\*\*", message["text"])
        marks = {
            (mark.get_attribute("data-cue-field"), mark.get_attribute("data-cue-value"))
            for mark in letter.find_elements(By.CSS_SELECTOR, "strong .letter-clue-icon")
        }
        assert marks == {(cue["field"], cue["value"]) for cue in message.get("visual_cues", [])}
        assert letter.find_element(By.TAG_NAME, "em").get_attribute("textContent") == f"Печать «{message['signature']}»"


def step_forward(driver):
    click(driver, "next-step")
    wait_for(driver, lambda browser: is_visible(browser, "confirmation"))
    click(driver, "confirmation-accept")
    wait_for(driver, lambda browser: not is_visible(browser, "confirmation"))


def check_game_code(driver, code, clipboard_available=True):
    assert by_id(driver, "game-code").get_attribute("value") == code
    driver.execute_script("""
        const available = arguments[0];
        Object.defineProperty(navigator, 'clipboard', {
            configurable: true,
            value: available ? {async writeText(code) { window.copiedScenario = code; }} : undefined
        });
    """, clipboard_available)
    try:
        click(driver, "copy-game-code")
        if clipboard_available:
            wait_for(driver, lambda browser: by_id(browser, "game-copy-status").text == "Код скопирован.")
            assert driver.execute_script("return window.copiedScenario") == code
        else:
            status = "Код выделен. Скопируйте его вручную."
            wait_for(driver, lambda browser: by_id(browser, "game-copy-status").text == status)
            assert driver.execute_script("""
                const input = document.activeElement;
                return input.value.slice(input.selectionStart, input.selectionEnd);
            """) == code
    finally:
        driver.execute_script("delete navigator.clipboard; delete window.copiedScenario;")


def open_setup(driver, base, code=None):
    driver.get(base + ("?" + urlencode({"code": code}) if code else ""))
    wait_for(driver, lambda browser: is_visible(browser, "setup"))


def screenshot(driver, directory, filename, framed=False):
    if directory is None:
        return
    directory.mkdir(parents=True, exist_ok=True)
    path = str(directory / filename)
    if framed:
        driver.switch_to.default_content()
        frame = by_id(driver, "phone")
        frame.screenshot(path)
        driver.switch_to.frame(frame)
    else:
        driver.save_screenshot(path)


def browser_checks(driver, base, screenshots):
    driver.set_window_size(1360, 844)
    open_setup(driver, base)
    screenshot(driver, screenshots, "desktop-setup.png")

    by_id(driver, "scenario-code").send_keys("NOT-A-SCENARIO", Keys.RETURN)
    assert is_visible(driver, "code-error")
    click(driver, "random-scenario")
    assert not is_visible(driver, "code-error")
    previous = by_id(driver, "copy-code").text
    click(driver, "random-scenario")
    assert by_id(driver, "copy-code").text != previous
    width = driver.execute_script("return innerWidth")
    assert width >= 1000

    cases = load_scenarios()
    for case in cases:
        open_setup(driver, base, case["id"])
        assert by_id(driver, "scenario-title").text == case["title"]
        assert by_id(driver, "scenario-prologue").text == case["prologue"]
        click(driver, "open-scenario")
        wait_for(driver, lambda browser: is_visible(browser, "game"))
        check_game_code(driver, case["id"])
        assert_view(driver, case, 0, None)
        assert_guest_layout(driver, case["guest_count"])
        assert not by_id(driver, "previous-step").is_enabled()

        for step in range(1, len(case["timeline"])):
            if step == 1:
                click(driver, "next-step")
                wait_for(driver, lambda browser: is_visible(browser, "confirmation"))
                by_id(driver, "confirmation").find_element(By.CSS_SELECTOR, '[value="cancel"]').click()
                wait_for(driver, lambda browser: not is_visible(browser, "confirmation"))
                assert_view(driver, case, 0, None)
            step_forward(driver)
            assert_view(driver, case, step, None)
            if step == 2 * case["source"]["twist_before_dish"] - 1:
                click(driver, "previous-step")
                assert_view(driver, case, step - 1, None)
                step_forward(driver)
                assert_view(driver, case, step, None)
            if step == 1:
                assert_guest_layout(driver, case["guest_count"])
                assert driver.execute_script("""
                    return document.querySelector('.guests-panel').getBoundingClientRect().left
                        < document.querySelector('.course-panel').getBoundingClientRect().left;
                """)
                assert driver.execute_script("""
                    return document.querySelector('.guest-grid').getBoundingClientRect().bottom
                        <= document.querySelector('#game-footer').getBoundingClientRect().top;
                """), "The full guest grid should fit above the navigation"
                if screenshots and case["player_count"] in (2, 6):
                    suffix = case["guest_count"]
                    screenshot(driver, screenshots, f"desktop-guests-{suffix}.png")
        assert not by_id(driver, "next-step").is_enabled()
        click(driver, "previous-step")
        assert_view(driver, case, len(case["timeline"]) - 2, None)
        click(driver, "back-to-setup")

    case = next(s for s in cases if s["player_count"] == 4)
    open_setup(driver, base, case["id"])
    driver.execute_script("""
        const phone = document.createElement('iframe');
        phone.id = 'phone';
        phone.src = location.href;
        phone.style.cssText = 'display:block;width:390px;height:100vh;border:0';
        document.body.replaceChildren(phone);
    """)
    driver.switch_to.frame(by_id(driver, "phone"))
    wait_for(driver, lambda browser: is_visible(browser, "setup"))
    assert driver.execute_script("return innerWidth") == 390
    assert_no_overflow(driver)
    screenshot(driver, screenshots, "mobile-setup.png", framed=True)
    select_player(driver, 2)
    click(driver, "open-scenario")
    wait_for(driver, lambda browser: is_visible(browser, "game"))
    assert_view(driver, case, 0, 2)
    assert_guest_layout(driver, case["guest_count"])
    click(driver, "tab-letters")
    assert is_visible(driver, "letters-panel")
    check_game_code(driver, case["id"])
    check_game_code(driver, case["id"], clipboard_available=False)
    assert is_visible(driver, "letters-panel")
    driver.switch_to.default_content()
    frame = by_id(driver, "phone")
    driver.execute_script("arguments[0].style.width = '320px'", frame)
    driver.switch_to.frame(frame)
    assert driver.execute_script("return innerWidth") == 320
    assert_no_overflow(driver)
    assert_view(driver, case, 0, 2)
    click(driver, "tab-feast")
    assert_guest_layout(driver, case["guest_count"])
    click(driver, "tab-letters")
    screenshot(driver, screenshots, "mobile-narrow.png", framed=True)
    driver.switch_to.default_content()
    driver.execute_script("arguments[0].style.width = '390px'", by_id(driver, "phone"))
    driver.switch_to.frame(by_id(driver, "phone"))
    for step in range(1, len(case["timeline"])):
        step_forward(driver)
        assert_view(driver, case, step, 2)
        if step == 1:
            screenshot(driver, screenshots, "mobile-letters.png", framed=True)
            click(driver, "previous-step")
            assert_view(driver, case, 0, 2)
            step_forward(driver)
            old = by_id(driver, "game-title")
            driver.execute_script("location.reload()")
            wait_for(driver, lambda browser: old.id != by_id(browser, "game-title").id and is_visible(browser, "game"))
            assert is_visible(driver, "letters-panel")
            assert_view(driver, case, 1, 2)
            by_id(driver, "tab-letters").send_keys(Keys.ARROW_LEFT)
            assert is_visible(driver, "feast-panel")
            assert_guest_layout(driver, case["guest_count"])
            screenshot(driver, screenshots, "mobile-feast.png", framed=True)
            driver.execute_script("document.querySelector('.guests-panel').scrollIntoView()")
            screenshot(driver, screenshots, "mobile-guests.png", framed=True)
            click(driver, "tab-letters")
    click(driver, "back-to-setup")
    select_player(driver, 3)
    click(driver, "open-scenario")
    wait_for(driver, lambda browser: is_visible(browser, "game"))
    assert_view(driver, case, 0, 3)
    click(driver, "back-to-setup")
    select_player(driver, 2)
    assert is_visible(driver, "restart-scenario")
    click(driver, "restart-scenario")
    wait_for(driver, lambda browser: is_visible(browser, "confirmation"))
    click(driver, "confirmation-accept")
    wait_for(driver, lambda browser: is_visible(browser, "game"))
    assert_view(driver, case, 0, 2)
    driver.switch_to.default_content()

    driver.get(base + "rules.html")
    assert "правила прототипа" in driver.find_element(By.TAG_NAME, "h1").text
    assert len(driver.find_elements(By.CSS_SELECTOR, ".rules table")) == 2
    assert len(driver.find_elements(By.CSS_SELECTOR, ".rules table:last-of-type tbody tr")) == 3
    assert by_id(driver, "score-example")
    assert "Ваш итог — 7 очков." in text(driver, ".rules")
    print(f"Firefox: sizes 2–6, desktop {width}px, phone 320px and 390px, code copying, navigation, persistence and disclosure OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="URL of the served artifact, including its base path")
    parser.add_argument("--firefox")
    parser.add_argument("--geckodriver")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    options = Options()
    options.add_argument("-headless")
    if args.firefox:
        options.binary_location = args.firefox
    service = Service(executable_path=args.geckodriver)
    with webdriver.Firefox(service=service, options=options) as browser:
        browser_checks(browser, args.url.rstrip("/") + "/", args.screenshots)
