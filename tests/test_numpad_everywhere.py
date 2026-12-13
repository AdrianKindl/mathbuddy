"""Spec 023: the numpad on every screen where a number is typed, on touch devices.

022 brought the numpad to Tests. Here it comes to Trainer sessions, Tricks and
Textbook practice, Number Chain and both Sudokus, with the keys each kind of
answer needs. Late clicks after a session, round or chain has ended are
ignored, as in 018 for Tests. The browser part is checked as text, like in
tests/test_numpad.py.
"""

import random
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import design
import knowledge_content
import knowledge_db
import textbook
import textbook_content
import textbook_ui
import trainer_db
import trainer_ui
import ui_components
from tasks import LEVELS
from textbook import AnswerType
from trainer_tasks import NUMBER_TYPES, SPECIAL, SPECIAL_TRAININGS, AnswerKind, Topic, format_answer, generate_task

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app.py"
CATEGORY_OF = {"B": "basics", "F": "fractions", "C": "case_interview", "E": "estimating"}


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("MATHBUDDY_DB", str(tmp_path / "test.db"))


@pytest.fixture(autouse=True)
def fast_sleep(monkeypatch):
    real_sleep = time.sleep
    monkeypatch.setattr(time, "sleep", lambda seconds: real_sleep(min(seconds, 0.01)))


# --- Reading the markup ---


class _Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.wrapper: dict | None = None
        self.keys: list[dict] = []
        self.splits = 0
        self._key: dict | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "data-mb-numpad" in attributes and self.wrapper is None:
            self.wrapper = attributes
        if tag == "div" and "mb-split" in (attributes.get("class") or ""):
            self.splits += 1
        if tag == "button":
            self._key = {**attributes, "label": ""}
            self.keys.append(self._key)

    def handle_endtag(self, tag):
        if tag == "button":
            self._key = None

    def handle_data(self, data):
        if self._key is not None:
            self._key["label"] += data.strip()


def parse(markup: str) -> _Markup:
    parser = _Markup()
    parser.feed(markup)
    return parser


def numpads(at: AppTest) -> list[_Markup]:
    return [parse(element.proto.body) for element in at.get("html")
            if element.proto.body.startswith('<div class="mb-numpad')]  # fmt: skip


def key_values(markup: str) -> list[str]:
    return [key["data-mb-key"] for key in parse(markup).keys]


DIGITS = ["7", "8", "9", "4", "5", "6", "1", "2", "3"]


def digit_count(text: str) -> int:
    return sum(character.isdigit() for character in text)


# --- Markup: the left key(s) ---


def test_tests_numpad_is_unchanged():
    pad = parse(ui_components.numpad_html("", 2, 0))
    assert [key["data-mb-key"] for key in pad.keys] == [*DIGITS, "ok", "0", "back"]
    assert "data-mb-ok" in pad.wrapper
    assert pad.splits == 0


@pytest.mark.parametrize(("left", "label"), [((".",), "."), (("/",), "/")])
def test_a_decimal_point_or_fraction_bar_replaces_ok(left, label):
    markup = ui_components.numpad_html("tr_", 3, 1, left=left)
    pad = parse(markup)
    assert key_values(markup) == [*DIGITS, left[0], "0", "back"]
    assert pad.keys[9]["label"] == label
    assert "data-mb-ok" not in pad.wrapper  # the Submit button stays visible


@pytest.mark.parametrize("left", [("minus", "ok"), ("minus", ".")])
def test_a_minus_shares_the_left_cell(left):
    markup = ui_components.numpad_html("tb_", 2, 4, left=left)
    pad = parse(markup)
    assert key_values(markup) == [*DIGITS, *left, "0", "back"]
    assert pad.splits == 1
    labels = {key["data-mb-key"]: key["label"] for key in pad.keys}
    assert labels["minus"] == "−"
    assert ("data-mb-ok" in pad.wrapper) == ("ok" in left)


def test_every_special_key_has_a_readable_label():
    keys = parse(ui_components.numpad_html("tb_", 2, 0, left=("minus", "."))).keys
    labels = {key["data-mb-key"]: key.get("aria-label") for key in keys}
    assert labels["minus"] == "Minus sign"
    assert labels["."] == "Decimal point"
    keys = parse(ui_components.numpad_html("tr_", 2, 0, left=("/",))).keys
    assert {key["data-mb-key"]: key.get("aria-label") for key in keys}["/"] == "Fraction bar"


def test_without_automatic_submit_there_is_no_digit_count():
    wrapper = parse(ui_components.numpad_html("tb_", 3, 2, auto_submit=False)).wrapper
    assert "data-mb-digits" not in wrapper
    assert wrapper["data-mb-attempt"] == "2"


@pytest.mark.parametrize("left", [(), ("x",), ("ok", ".", "/")])
def test_unknown_or_too_many_left_keys_are_refused(left):
    with pytest.raises(ValueError):
        ui_components.numpad_html("tr_", 2, 0, left=left)


@pytest.mark.parametrize(("size", "keys"), [(6, ["4", "5", "6", "1", "2", "3"]), (9, DIGITS)])
def test_sudoku_numpad_has_one_key_per_number(size, keys):
    markup = ui_components.cell_numpad_html(size, 5)
    pad = parse(markup)
    assert key_values(markup) == keys
    assert pad.wrapper["data-mb-target"] == "cell"
    assert pad.wrapper["data-mb-digits"] == "1"  # one number fills a cell
    assert pad.wrapper["data-mb-attempt"] == "5"
    assert all(key.get("type") == "button" for key in pad.keys)


# --- Which keys each answer gets ---


TRAINER_TOPICS = [(group, name) for group, names in NUMBER_TYPES.items() for name in names]
TRAINER_TOPICS += [(SPECIAL, name) for name in SPECIAL_TRAININGS]


@pytest.mark.parametrize(("group", "name"), TRAINER_TOPICS)
def test_trainer_keys_fit_every_generated_answer(group, name):
    rng = random.Random(3)
    for level in LEVELS:
        for _ in range(40):
            task = generate_task([Topic(group, name, level)], rng)
            keys = trainer_ui.numpad_for(task)
            shown = format_answer(task)
            assert keys.digits == digit_count(shown), shown
            assert keys.auto_submit
            expected = {AnswerKind.WHOLE: ("ok",), AnswerKind.DECIMAL: (".",),
                        AnswerKind.MONEY: (".",), AnswerKind.FRACTION: ("/",)}[task.kind]  # fmt: skip
            assert keys.left == expected
            assert "minus" not in keys.left and task.answer >= 0  # no Trainer answer is negative


def textbook_tasks(article_id, count=40):
    rng = random.Random(5)
    return [textbook.generate_task(article_id, level, rng) for level in LEVELS for _ in range(count)]


ARTICLES = [article.id for category in textbook_content.CATEGORIES for article in category.articles]


@pytest.mark.parametrize("article_id", ARTICLES)
def test_textbook_keys_fit_every_generated_answer(article_id):
    for task in textbook_tasks(article_id):
        keys = textbook_ui.numpad_for(task)
        if task.kind == AnswerType.CHOICE:
            assert keys is None  # the choice buttons stay
            continue
        assert ("minus" in keys.left) == (article_id in textbook_ui.NEGATIVE_ARTICLES)
        if task.kind == AnswerType.DECIMAL:
            assert "." in keys.left and "ok" not in keys.left
            assert keys.digits == digit_count(textbook.answer_text(task))
            assert keys.auto_submit
        elif task.kind == AnswerType.ESTIMATE:
            assert "ok" in keys.left and not keys.auto_submit
        else:
            assert "ok" in keys.left and keys.auto_submit
            assert keys.digits == len(str(abs(task.answer)))


def test_the_possibly_negative_articles_are_exactly_those_with_negative_answers():
    negative = set()
    for article_id in ARTICLES:
        for task in textbook_tasks(article_id, count=80):
            if task.kind != AnswerType.CHOICE and task.answer < 0:
                negative.add(article_id)
    assert negative == set(textbook_ui.NEGATIVE_ARTICLES)


# --- The screens (AppTest) ---


def go_to(at, section):
    at.radio(key="nav").set_value(section).run()
    assert not at.exception


def click(at, key):
    at.button(key=key).click().run()
    assert not at.exception
    return at


def open_app():
    at = AppTest.from_file(APP, default_timeout=10).run()  # signed in by tests/conftest.py
    assert not at.exception
    return at


def start_trainer(mode="Task count", limit=5):
    at = open_app()
    go_to(at, "Trainer")
    at.button_group(key="tr_mode").set_value(mode).run()
    at.number_input(key="tr_limit_tasks").set_value(limit).run()
    return click(at, "tr_start")


def start_tricks():
    at = open_app()
    go_to(at, "Knowledge")
    category = knowledge_content.CATEGORIES[0]
    click(at, f"kn_category_{category.id}")
    click(at, f"kn_trick_{category.tricks[0].id}")
    click(at, "kn_practice")
    at.button_group(key="kn_level").set_value("Easy")
    return click(at, "kn_start")


def start_textbook(article_id):
    at = open_app()
    go_to(at, "Knowledge")
    at.button_group(key="kn_mode").set_value("Textbook").run()
    click(at, f"tb_category_{CATEGORY_OF[article_id[0]]}")
    click(at, f"tb_article_{article_id}")
    click(at, "tb_practice")
    at.button_group(key="tb_level").set_value("Easy")
    return click(at, "tb_start")


def open_game(at, choice):
    go_to(at, "Games")
    click(at, "game_tile_" + choice.lower().replace(" ", "_"))
    at.selectbox(key="game_level").set_value("Easy")
    return click(at, "new_game")


def test_trainer_session_draws_its_numpad():
    at = start_trainer()
    (pad,) = numpads(at)
    task = at.session_state["tr_task"]
    keys = trainer_ui.numpad_for(task)
    assert pad.wrapper["data-mb-prefix"] == "tr_"
    assert pad.wrapper["data-mb-digits"] == str(keys.digits)
    assert pad.wrapper["data-mb-attempt"] == str(at.session_state["tr_attempt"])


def test_tricks_round_draws_its_numpad():
    at = start_tricks()
    (pad,) = numpads(at)
    task = knowledge_round_task(at)
    assert pad.wrapper["data-mb-prefix"] == "kn_"
    assert pad.wrapper["data-mb-digits"] == str(len(str(abs(task.answer))))
    assert pad.wrapper["data-mb-attempt"] == str(at.session_state["kn_attempt"])


def knowledge_round_task(at):
    import knowledge

    return knowledge.current_task(at.session_state["kn_round"])


@pytest.mark.parametrize("article_id", ["C2", "B3", "E1"])
def test_textbook_round_draws_the_numpad_its_task_needs(article_id):
    at = start_textbook(article_id)
    task = textbook.current_task(at.session_state["tb_round"])
    keys = textbook_ui.numpad_for(task)
    (pad,) = numpads(at)
    assert pad.wrapper["data-mb-prefix"] == "tb_"
    assert [key["data-mb-key"] for key in pad.keys][9:-2] == list(keys.left)
    assert ("data-mb-digits" in pad.wrapper) == keys.auto_submit


def test_textbook_choice_task_draws_no_numpad():
    at = start_textbook("F2")  # F2 only asks multiple-choice questions
    assert textbook.current_task(at.session_state["tb_round"]).kind == AnswerType.CHOICE
    assert numpads(at) == []


def test_number_chain_answer_draws_its_numpad():
    at = open_app()
    open_game(at, "Number Chain")
    assert numpads(at) == []  # not before the chain was shown
    click(at, "chain_start")
    (pad,) = numpads(at)
    assert pad.wrapper["data-mb-prefix"] == "chain_"
    assert pad.wrapper["data-mb-digits"] == str(len(str(at.session_state["chain"].chain.result)))
    assert "data-mb-ok" in pad.wrapper


@pytest.mark.parametrize(("choice", "size"), [("Mini Sudoku", 6), ("Sudoku", 9)])
def test_sudoku_draws_a_numpad_for_its_cells(choice, size):
    at = open_app()
    open_game(at, choice)
    (pad,) = numpads(at)
    assert pad.wrapper["data-mb-target"] == "cell"
    assert len(pad.keys) == size


def test_games_with_their_own_buttons_draw_no_numpad():
    for choice in ("Magic Square", "Number Hunt"):
        at = open_app()
        open_game(at, choice)
        assert numpads(at) == [], choice


def test_numpads_are_asked_for_by_the_screens_of_this_spec():
    source = {name: (ROOT / name).read_text(encoding="utf-8") for name in
              ("app.py", "trainer_ui.py", "practice_ui.py", "knowledge_ui.py", "textbook_ui.py")}  # fmt: skip
    assert "numpad_digits=" in source["trainer_ui.py"]
    assert "numpad_digits=" in source["practice_ui.py"]
    assert "numpad=" in source["knowledge_ui.py"] and "numpad=" in source["textbook_ui.py"]
    assert 'numpad_html("chain_"' in source["app.py"]
    assert "cell_numpad_html(" in source["app.py"]


# --- Late clicks (as 018 for Tests) ---


# AppTest keeps the clicks made on a screen copy. The late tap therefore comes
# from a copy that gets no other click, and the finishing tap from a fresh copy
# of the same screen (at.run()), as a browser sends one tap at a time.


def test_a_late_trainer_click_after_the_session_ended_is_ignored():
    at = start_trainer(limit=5)
    for _ in range(4):
        click(at, "tr_skip")
    late = at.button(key="tr_submit")  # the tap still on its way
    at.run()
    click(at, "tr_skip")  # the fifth task: the session is finished and saved
    assert at.session_state["tr_phase"] == "result"
    saved = trainer_db.list_sessions()
    assert len(saved) == 1

    at.session_state["tr_answer"] = "7"  # the browser still sends the old field as well
    late.click().run()
    assert not at.exception, [error.message for error in at.exception]
    assert at.session_state["tr_phase"] == "result"
    assert trainer_db.list_sessions() == saved


def test_a_late_practice_click_after_the_round_ended_is_ignored():
    at = start_tricks()
    for _ in range(9):
        click(at, "kn_skip")
    late = at.button(key="kn_submit")  # the tap still on its way
    at.run()
    click(at, "kn_skip")  # the tenth task: the round is completed and saved
    assert at.session_state["kn_screen"] == "result"
    saved = knowledge_db.list_rounds()
    assert len(saved) == 1

    at.session_state["kn_answer"] = "7"
    late.click().run()
    assert not at.exception, [error.message for error in at.exception]
    # AppTest replays every button of the old screen, "Back to trick" too, and a
    # late tap on that one rightly goes back to the trick. What matters: no
    # error, and the round is not answered again or saved twice.
    assert knowledge_db.list_rounds() == saved
    assert at.session_state["kn_screen"] in ("result", "trick")


def test_a_late_chain_answer_after_the_chain_was_answered_changes_nothing():
    at = open_app()
    open_game(at, "Number Chain")
    click(at, "chain_start")
    late = at.button(key="chain_submit")  # a second tap still on its way
    at.run()
    game = at.session_state["chain"]
    at.text_input(key="chain_answer").input(str(game.chain.result))
    click(at, "chain_submit")  # answered: the next chain waits for its start
    after = at.session_state["chain"]
    assert after.score == 1 and at.session_state["chain_phase"] == "ready"

    at.session_state["chain_answer"] = "7"  # a second tap was already on its way
    late.click().run()
    assert not at.exception, [error.message for error in at.exception]
    assert at.session_state["chain"] == after  # no point, no life, the next chain untouched
    assert at.session_state["chain_phase"] == "ready"


# --- The browser part (design.js) ---


def numpad_script() -> str:
    script = design.script()
    return script[script.index("Numpad (spec 022)"):]


def test_script_handles_the_point_the_fraction_bar_and_the_minus():
    part = numpad_script()
    assert 'value === "."' in part and '"0."' in part
    assert 'value === "/"' in part
    assert 'value === "minus"' in part
    assert '.replace(/\\D/g, "")' in part  # only digits count for the automatic submit


def test_script_brings_a_numpad_below_the_fold_into_view_once():
    part = numpad_script()
    assert "pad.__mbShown" in part
    assert 'scrollIntoView({ block: "end" })' in part


def test_script_fills_and_commits_the_selected_sudoku_cell():
    part = numpad_script()
    assert 'mbTarget === "cell"' in part
    assert '.st-key-sudoku_grid input' in part
    assert 'new KeyboardEvent("keydown", { key: "Enter"' in part
    assert '"mb-selected"' in part


# --- The look (design.css) ---


def touch_blocks(css: str) -> str:
    found = []
    for match in re.finditer(r"@media \(hover: none\) and \(pointer: coarse\) \{", css):
        depth, index = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[index], 0)
            index += 1
        found.append(css[match.end():index - 1])
    return "\n".join(found)


def test_stylesheet_has_half_width_keys_and_a_selected_cell():
    touch = touch_blocks(design.stylesheet())
    assert re.search(r"\.mb-split\s*\{[^}]*grid-template-columns: repeat\(2, ", touch)
    assert re.search(r"\.mb-selected[^{]*\{", touch)


def test_stylesheet_hides_submit_only_where_ok_replaces_it():
    touch = touch_blocks(design.stylesheet())
    rule = re.search(r"\.stApp:has\(\[data-mb-numpad\]\[data-mb-ok\]\)([^{]*)\{[^}]*display: none", touch)
    assert rule
    for key in ("tr_submit", "kn_submit", "tb_submit", "chain_submit"):
        assert key in rule.group(1)


def test_numpad_fields_show_no_placeholder_on_touch_devices():
    """iPhone review of 023: only the typed number appears in the field."""
    touch = touch_blocks(design.stylesheet())
    rule = re.search(r"\.stApp:has\(\[data-mb-numpad\]\) :is\(([^)]*)\) input::placeholder\s*\{([^}]*)\}", touch)
    assert rule
    for key in ("st-key-answer", "st-key-tr_answer", "st-key-kn_answer", "st-key-tb_answer", "st-key-chain_answer"):
        assert key in rule.group(1)
    assert "color: transparent" in rule.group(2)
    # Outside the touch rules the placeholder style of laptops stays as it was.
    css = design.stylesheet()
    assert "input::placeholder {" in css[: css.index("21. Numpad")]


def test_stylesheet_keeps_the_answer_visible_in_every_field():
    touch = touch_blocks(design.stylesheet())
    assert re.search(r'\.stApp \[data-testid="stTextInputRootElement"\]\[data-mb-echo\]::after', touch)
