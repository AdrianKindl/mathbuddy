"""Spec 022: our own numpad for the running Tests screen on touch devices.

The numpad's markup comes from ui_components.numpad_html and is drawn inside
the answer form. Its behaviour (typing, ⌫, OK, automatic submit) runs in the
browser in design.js, and its look is in design.css, limited to touch devices
by the media query below. A laptop must not change at all. AppTest has no
browser, so the script and the stylesheet are checked as text, like the logo
easter egg (tests/test_design_hiccup.py).
"""

import ast
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import design
import runs
import ui_components

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app.py"
TOUCH = "(hover: none) and (pointer: coarse)"
# Bottom row OK 0 ⌫, like the number-trainer app Adrian showed after the iPhone test.
KEY_LABELS = ["7", "8", "9", "4", "5", "6", "1", "2", "3", "OK", "0", "⌫"]
KEY_VALUES = ["7", "8", "9", "4", "5", "6", "1", "2", "3", "ok", "0", "back"]


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("MATHBUDDY_DB", str(tmp_path / "test.db"))


@pytest.fixture(autouse=True)
def fast_sleep(monkeypatch):
    real_sleep = time.sleep
    monkeypatch.setattr(time, "sleep", lambda seconds: real_sleep(min(seconds, 0.01)))


# --- Reading the markup ---


class _Markup(HTMLParser):
    """Collects the numpad wrapper's attributes and its keys."""

    def __init__(self):
        super().__init__()
        self.wrapper: dict | None = None
        self.keys: list[dict] = []
        self.tags: list[str] = []
        self._key: dict | None = None

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        attributes = dict(attrs)
        if "data-mb-numpad" in attributes and self.wrapper is None:
            self.wrapper = attributes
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


def numpad_bodies(at: AppTest) -> list[str]:
    """The numpads drawn by numpad_html. Not the design script, which names the selector."""
    return [element.proto.body for element in at.get("html")
            if element.proto.body.startswith('<div class="mb-numpad"')]  # fmt: skip


def start_test(test_type="Addition", level="Easy"):
    at = AppTest.from_file(APP, default_timeout=10).run()  # signed in by tests/conftest.py
    at.button_group(key="test_type").set_value(test_type)
    at.button_group(key="level").set_value(level)
    at.button(key="start").click().run()
    assert not at.exception
    return at


def digits_of(answer: int) -> int:
    return len(str(abs(answer)))


# --- The markup (ui_components.numpad_html) ---


def test_numpad_has_twelve_buttons_in_the_order_of_a_phone_numpad():
    pad = parse(ui_components.numpad_html("", 2, 0))
    assert [key["label"] for key in pad.keys] == KEY_LABELS
    assert [key.get("data-mb-key") for key in pad.keys] == KEY_VALUES
    assert all(key.get("type") == "button" for key in pad.keys)  # never a form submit


def test_delete_and_ok_keys_have_readable_labels():
    keys = {key["data-mb-key"]: key for key in parse(ui_components.numpad_html("", 2, 0)).keys}
    assert keys["back"].get("aria-label") == "Delete last digit"
    assert keys["ok"].get("aria-label") == "Submit answer"


def test_wrapper_carries_prefix_digit_count_and_attempt():
    wrapper = parse(ui_components.numpad_html("tr_", 3, 7)).wrapper
    assert wrapper is not None
    assert wrapper.get("data-mb-prefix") == "tr_"
    assert wrapper.get("data-mb-digits") == "3"
    assert wrapper.get("data-mb-attempt") == "7"


def test_markup_has_no_script_and_no_answer():
    markup = ui_components.numpad_html("", 4, 12)
    tags = parse(markup).tags
    assert "script" not in tags
    assert "answer" not in markup.lower().replace("submit answer", "")


@pytest.mark.parametrize("digits", [0, -1])
def test_a_digit_count_below_one_is_refused(digits):
    with pytest.raises(ValueError):
        ui_components.numpad_html("", digits, 0)


# --- The running Tests screen (AppTest) ---


def test_running_test_draws_one_numpad_inside_the_answer_form():
    at = start_test()
    bodies = numpad_bodies(at)
    assert len(bodies) == 1

    form = at.get("form")[0]
    inside = []

    def walk(node):
        if getattr(node, "type", None) == "html" and "data-mb-numpad" in node.proto.body:
            inside.append(node)
        for child in getattr(node, "children", {}).values():
            walk(child)

    walk(form)
    assert len(inside) == 1, "the numpad is drawn inside the answer form"


@pytest.mark.parametrize(
    ("test_type", "level"), [("Addition", "Easy"), ("Multiplication", "Pro"), ("Addition", "Pro")]
)
def test_numpad_knows_the_digit_count_and_attempt_of_the_current_task(test_type, level):
    at = start_test(test_type, level)
    wrapper = parse(numpad_bodies(at)[0]).wrapper
    task = at.session_state["current_task"]
    assert wrapper["data-mb-digits"] == str(digits_of(task.answer))
    assert wrapper["data-mb-attempt"] == str(at.session_state["attempt"])
    assert wrapper["data-mb-prefix"] == ""


def test_numpad_follows_the_next_task_after_an_answer_a_skip_and_ignored_input():
    at = start_test("Multiplication", "Medium")
    for action in ("right", "wrong", "skip", "letters"):
        task = at.session_state["current_task"]
        if action == "skip":
            at.button(key="skip").click().run()
        else:
            raw = {"right": task.answer, "wrong": task.answer + 1, "letters": "abc"}[action]
            at.text_input(key="answer").input(str(raw))
            at.button(key="submit").click().run()
        assert not at.exception
        wrapper = parse(numpad_bodies(at)[0]).wrapper
        current = at.session_state["current_task"]
        assert wrapper["data-mb-digits"] == str(digits_of(current.answer)), action
        assert wrapper["data-mb-attempt"] == str(at.session_state["attempt"]), action


def test_the_answer_itself_never_reaches_the_numpad():
    at = start_test("Multiplication", "Pro")  # answers of three or four digits
    body = numpad_bodies(at)[0]
    answer = str(at.session_state["current_task"].answer)
    assert answer not in body


def test_the_answer_form_keeps_its_field_submit_and_skip():
    at = start_test()
    assert at.text_input(key="answer") is not None
    assert at.button(key="submit") is not None
    assert at.button(key="skip") is not None
    assert at.button(key="abort") is not None


def test_select_and_result_screens_draw_no_numpad():
    at = AppTest.from_file(APP, default_timeout=10).run()
    assert numpad_bodies(at) == []  # the select screen

    at.button(key="start").click().run()
    at.button(key="abort").click().run()
    assert at.session_state["phase"] == "select"
    assert numpad_bodies(at) == []


def test_only_the_running_tests_screen_asks_for_a_numpad():
    """Spec 022 limited the numpad to Tests. Spec 023 adds the Trainer
    (trainer_ui.py) and Tricks / Textbook practice (practice_ui.py); the answer
    forms of other screens still draw none."""
    callers = []
    for path in ROOT.glob("*.py"):
        if path.name == "install_trainer.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "answer_form"
                    and any(keyword.arg == "numpad_digits" for keyword in node.keywords)):  # fmt: skip
                callers.append(path.name)
    assert sorted(callers) == ["app.py", "practice_ui.py", "trainer_ui.py"]
    running = next(
        node for node in ast.parse(APP.read_text(encoding="utf-8")).body
        if isinstance(node, ast.FunctionDef) and node.name == "render_running"
    )  # fmt: skip
    calls = [n for n in ast.walk(running) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "answer_form"]
    assert any(any(k.arg == "numpad_digits" for k in call.keywords) for call in calls)


# --- The browser part (design.js) ---


def numpad_script() -> str:
    script = design.script()
    start = script.find("Numpad (spec 022)")
    assert start != -1, "design.js has a numpad section marked 'Numpad (spec 022)'"
    return script[start:]


def test_script_binds_one_delegated_listener_once():
    part = numpad_script()
    guard = part.index("if (!doc.__mbNumpadBound) {")
    assert "doc.__mbNumpadBound = true;" in part[guard:guard + 80]
    bound = part[guard:]
    assert re.search(r'doc\.addEventListener\("pointerdown", [\s\S]*?, true\);', bound)
    assert "event.preventDefault()" in bound
    assert "[data-mb-numpad]" in part


def test_script_only_acts_on_touch_devices():
    assert f'window.matchMedia("{TOUCH}")' in numpad_script()


def test_script_types_with_the_native_setter_and_an_input_event():
    part = numpad_script()
    assert re.search(r'Object\.getOwnPropertyDescriptor\(\s*(window\.)?HTMLInputElement\.prototype,\s*"value"\s*\)\.set', part)
    assert re.search(r'dispatchEvent\(new Event\("input", \{ bubbles: true \}\)\)', part)
    assert ".st-key-${prefix}answer input" in part


def test_script_deletes_submits_and_submits_automatically():
    part = numpad_script()
    assert '"back"' in part and ".slice(0, -1)" in part  # ⌫ removes the last digit
    assert '"ok"' in part
    assert ".st-key-${prefix}submit button" in part  # OK does what Enter does
    assert "mbDigits" in part  # automatic submit at the answer's digit count


def test_script_keeps_the_submitted_answer_visible_until_the_next_task():
    """The form empties the field when it sends; the whole number stays shown (iPhone test)."""
    part = numpad_script()
    assert re.search(r'setAttribute\("data-mb-echo", field\.value\)', part)
    assert 'removeAttribute("data-mb-echo")' in part
    assert "echoAttempt" in part  # removed only when the next task (attempt) arrives


def test_stylesheet_shows_the_kept_answer_like_typed_text():
    touch = touch_blocks(design.stylesheet())
    rule = re.search(r"\[data-mb-echo\]::after\s*\{([^}]*)\}", touch)
    assert rule, "the kept answer is drawn over the field"
    assert "content: attr(data-mb-echo)" in rule.group(1)
    assert "pointer-events: none" in rule.group(1)


def test_script_locks_the_keys_until_the_next_task():
    part = numpad_script()
    assert "mbAttempt" in part
    assert "1500" in part  # the fallback that unlocks after 1.5 s


def test_script_keeps_the_native_keyboard_closed_on_touch_devices():
    part = numpad_script()
    assert re.search(r'setAttribute\("inputmode", "none"\)', part)
    assert re.search(r'setAttribute\("readonly", ""\)', part)


# --- Focus (ui_components.answer_focus) ---


def test_focus_skips_touch_devices_and_keeps_focusing_on_a_laptop(monkeypatch):
    scripts = []
    monkeypatch.setattr(ui_components.st, "html", lambda body, **options: scripts.append(body))
    ui_components.answer_focus("", 3)
    script = scripts[0]
    assert f'matchMedia("{TOUCH}")' in script
    assert '.focus()' in script
    assert ".st-key-answer input" in script


# --- The look (design.css) ---


def touch_blocks(css: str) -> str:
    """All rules inside `@media (hover: none) and (pointer: coarse) { ... }`."""
    found = []
    for match in re.finditer(r"@media \(hover: none\) and \(pointer: coarse\) \{", css):
        depth, index = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[index], 0)
            index += 1
        found.append(css[match.end():index - 1])
    return "\n".join(found)


def test_stylesheet_hides_the_numpad_outside_touch_devices():
    css = design.stylesheet()
    outside = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)  # top level rules only
    rule = re.search(r'\[data-testid="stElementContainer"\]:has\(\.mb-numpad\)\s*\{([^}]*)\}', outside)
    assert rule and "display: none" in rule.group(1)


def test_stylesheet_draws_a_thumb_friendly_grid_on_touch_devices():
    touch = touch_blocks(design.stylesheet())
    assert touch, "design.css has rules for the touch media query"
    assert re.search(r"grid-template-columns: repeat\(3, ", touch)
    assert "touch-action: manipulation" in touch
    assert "user-select: none" in touch
    heights = [int(h) for h in re.findall(r"\.mb-numpad button\s*\{[^}]*min-height: (\d+)px", touch)]
    assert heights and min(heights) >= 52


def test_stylesheet_hides_submit_and_the_tab_bar_only_while_the_numpad_is_shown():
    touch = touch_blocks(design.stylesheet())
    assert re.search(r"\.stApp:has\(\[data-mb-numpad\]\)[^{]*\.st-key-submit[^{]*\{[^}]*display: none", touch)
    assert re.search(r"\.stApp:has\(\[data-mb-numpad\]\)[^{]*\.st-key-nav[^{]*\{[^}]*display: none", touch)


def test_stylesheet_calms_the_numpad_for_reduced_motion():
    css = design.stylesheet()
    calm = re.findall(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}", css, re.S)
    assert any(".mb-numpad" in block for block in calm)


# --- Untouched ---


def test_the_60_second_rule_is_unchanged():
    assert runs.TIME_LIMIT_SECONDS == 60
    assert "numpad" not in (ROOT / "runs.py").read_text(encoding="utf-8").lower()
