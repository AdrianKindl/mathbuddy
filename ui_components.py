"""Screen pieces shared by Tests (app.py), the Trainer (trainer_ui.py) and
Knowledge (knowledge_ui.py).

Streamlit only: no rules and no SQL. All screens use these, so they look and
behave the same.
"""

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

import streamlit as st

EXAMPLE_SEED = 7  # a fixed seed, so an example does not change on every rerun
FLASH_COLORS = {"green": "rgb(22, 163, 74)", "red": "rgb(220, 38, 38)"}
FLASH_MS = 700
# The browser media query for phones and tablets (spec 022). The same one is in
# design.css and design.js; a laptop with a mouse never matches it.
TOUCH_QUERY = "(hover: none) and (pointer: coarse)"
# The numpad keys in reading order: (data-mb-key, shown text). The bottom row is
# [left key(s)] 0 ⌫; Tests have OK on the left (spec 022).
NUMPAD_DIGIT_ROWS = (
    ("7", "7"), ("8", "8"), ("9", "9"),
    ("4", "4"), ("5", "5"), ("6", "6"),
    ("1", "1"), ("2", "2"), ("3", "3"),
)  # fmt: skip
NUMPAD_KEYS = (*NUMPAD_DIGIT_ROWS, ("ok", "OK"), ("0", "0"), ("back", "⌫"))
# Keys that can sit on the left of the bottom row (spec 023), with their text.
NUMPAD_LEFT_KEYS = {"ok": "OK", ".": ".", "/": "/", "minus": "−"}
NUMPAD_LABELS = {
    "back": "Delete last digit",
    "ok": "Submit answer",
    ".": "Decimal point",
    "/": "Fraction bar",
    "minus": "Minus sign",
}


@dataclass(frozen=True)
class NumpadKeys:
    """What a numpad needs for one task (spec 023).

    `digits` is the digit count of the answer as it is shown, `left` the key(s)
    left of the 0, and `auto_submit` whether the answer is sent at that count.
    """

    digits: int
    left: tuple[str, ...] = ("ok",)
    auto_submit: bool = True


def pick(widget, label: str, options, key: str, **options_for_widget) -> str:
    """One choice out of a few, as a row of buttons (st.pills or st.segmented_control).

    It cannot be empty and is remembered for the session, also while the
    widget is not on screen.
    """
    options = list(options)
    choice = widget(
        label,
        options,
        # Once the key exists, its value counts. A default as well would make
        # Streamlit warn when a callback sets the choice through session_state.
        default=None if key in st.session_state else options[0],
        required=True,
        key=key,
        persist_state="session",
        **options_for_widget,
    )
    return choice or options[0]


# --- Knowledge pieces, shared by Tricks and Textbook. A row or tile is
# (label, key, args): `args` is passed to the click handler. ---


def back_button(key: str, on_click: Callable, args: tuple = ()) -> None:
    st.button("← Back", key=key, on_click=on_click, args=args)


def tile_grid(tiles: list[tuple[str, str, tuple]], on_click: Callable, per_row: int = 3) -> None:
    """Tiles in rows of `per_row`. One row of columns at a time keeps their order."""
    for start in range(0, len(tiles), per_row):
        columns = st.columns(per_row)
        for column, (label, key, args) in zip(columns, tiles[start : start + per_row]):
            column.button(label, key=key, on_click=on_click, args=args, width="stretch")


def list_rows(rows: list[tuple[str, str, tuple]], on_click: Callable) -> None:
    for label, key, args in rows:
        st.button(label, key=key, on_click=on_click, args=args, width="stretch")


def card_header(title: str, category: str, difficulty: str) -> None:
    """A card's title with its category and difficulty tags."""
    st.markdown(f"**{title}**  \n:blue-badge[{category}] :orange-badge[{difficulty}]")


def previous_next_bar(
    prefix: str,
    previous_id: str | None,
    next_id: str | None,
    number: int,
    total: int,
    on_open: Callable,
) -> None:
    """Previous / next buttons, disabled at either end, with "2 / 5" between them."""
    left, middle, right = st.columns(3, vertical_alignment="center")
    left.button(
        "← Previous",
        key=f"{prefix}prev",
        disabled=previous_id is None,
        on_click=on_open,
        args=(previous_id,),
        width="stretch",
    )
    middle.markdown(f"<div style='text-align: center'>{number} / {total}</div>",
                    unsafe_allow_html=True)  # fmt: skip
    right.button(
        "Next →",
        key=f"{prefix}next",
        disabled=next_id is None,
        on_click=on_open,
        args=(next_id,),
        width="stretch",
    )


def example_box(prompt: str, text: str) -> None:
    """A bordered box with one example task. Display only."""
    with st.container(border=True):
        st.caption(f"Example task · {prompt}")
        st.markdown(f"**{text}**")


# --- The answer field: one form with Submit and Skip, the green / red flash and
# the cursor focus. `prefix` keeps each screen's keys apart: "" gives the keys
# "answer", "submit" and "skip", "tr_" gives "tr_answer", "tr_submit", … ---


def _key_button(value: str, text: str) -> str:
    css = {".": "point", "/": "slash"}.get(value, value)
    label = f' aria-label="{NUMPAD_LABELS[value]}"' if value in NUMPAD_LABELS else ""
    return (
        f'<button type="button" class="mb-key mb-key-{css}" data-mb-key="{value}"{label}>'
        f"{text}</button>"
    )


def numpad_html(
    prefix: str,
    digits: int,
    attempt: int,
    left: tuple[str, ...] = ("ok",),
    auto_submit: bool = True,
) -> str:
    """The on-screen numpad for touch devices (spec 022, 023). Markup only.

    design.js does the typing in the browser, so a tap never reruns the app.
    `digits` is the number of digits of the correct answer (for the automatic
    submit) – the answer itself never goes to the browser. `attempt` changes
    with every answer, so the browser knows when the next task has arrived.
    `left` is the key, or two keys sharing the cell, left of the 0: "ok", ".",
    "/" or "minus". Without `auto_submit` the digit count is left out.
    """
    if digits < 1:
        raise ValueError("A numpad needs a digit count of at least 1")
    if not 1 <= len(left) <= 2 or any(value not in NUMPAD_LEFT_KEYS for value in left):
        raise ValueError(f"Unknown left keys for a numpad: {left!r}")
    digit_keys = "".join(_key_button(value, text) for value, text in NUMPAD_DIGIT_ROWS)
    left_keys = "".join(_key_button(value, NUMPAD_LEFT_KEYS[value]) for value in left)
    if len(left) == 2:
        left_keys = f'<div class="mb-split">{left_keys}</div>'
    keys = digit_keys + left_keys + _key_button("0", "0") + _key_button("back", "⌫")
    count = f'data-mb-digits="{int(digits)}" ' if auto_submit else ""
    ok = 'data-mb-ok="" ' if "ok" in left else ""
    return (
        f'<div class="mb-numpad" data-mb-numpad="" data-mb-prefix="{escape(prefix)}" '
        f'{count}data-mb-attempt="{int(attempt)}" {ok}'
        f'role="group" aria-label="Numpad">{keys}</div>'
    )


def cell_numpad_html(size: int, attempt: int) -> str:
    """The numpad for a Sudoku grid (spec 023): one key per number, 1 to `size`.

    A key fills the selected empty cell and commits it at once, like typing
    the number and pressing Enter.
    """
    if not 1 <= size <= 9:
        raise ValueError("A Sudoku numpad has 1 to 9 keys")
    rows = [list(range(start, min(start + 3, size + 1))) for start in range(1, size + 1, 3)]
    keys = "".join(_key_button(str(n), str(n)) for row in reversed(rows) for n in row)
    return (
        f'<div class="mb-numpad mb-numpad-cells" data-mb-numpad="" data-mb-target="cell" '
        f'data-mb-digits="1" data-mb-attempt="{int(attempt)}" '
        f'role="group" aria-label="Numpad">{keys}</div>'
    )


def answer_form(
    prefix: str,
    on_submit: Callable[[], None],
    on_skip: Callable[[], None],
    placeholder: str | None = None,
    numpad_digits: int | None = None,
    attempt: int = 0,
    numpad_left: tuple[str, ...] = ("ok",),
    numpad_auto: bool = True,
) -> None:
    """With `numpad_digits`, touch devices get the numpad under the field (spec 022, 023)."""
    with st.form(f"{prefix}answer_form", clear_on_submit=True, border=False):
        st.text_input(
            "Answer", key=f"{prefix}answer", autocomplete="off", placeholder=placeholder
        )
        if numpad_digits is not None:
            st.html(numpad_html(prefix, numpad_digits, attempt, numpad_left, numpad_auto))
        submit_column, skip_column = st.columns(2)
        # Submit comes first, because Enter triggers the first button in a form.
        submit_column.form_submit_button(
            "Submit", key=f"{prefix}submit", type="primary", on_click=on_submit, width="stretch"
        )
        skip_column.form_submit_button(
            "Skip", key=f"{prefix}skip", on_click=on_skip, width="stretch"
        )


def answer_flash(prefix: str, color: str | None, attempt: int) -> None:
    """Flash the answer field "green" or "red". None shows no flash."""
    if color is None:
        return
    # A new animation name per attempt makes the same colour replay. The colour
    # holds for most of the flash, then fades back to the field's normal look.
    name = f"{prefix}flash-{attempt}"
    flash_color = FLASH_COLORS[color]
    st.html(
        f"""<style>
        @keyframes {name} {{
            0%, 60% {{
                background-color: {flash_color};
                border-color: {flash_color};
                box-shadow: 0 0 0 3px {flash_color}, 0 0 18px 6px {flash_color};
            }}
        }}
        .st-key-{prefix}answer [data-testid="stTextInputRootElement"] {{
            animation: {name} {FLASH_MS}ms ease-out;
        }}
        </style>"""
    )


def answer_focus(prefix: str, attempt: int) -> None:
    """Put the cursor back in the answer field. Clicking a button would move it away.

    `attempt` must change with every answer, so the script runs again.
    On a touch device with our numpad (spec 022) the field is not focused, so
    the phone's own keyboard never opens; everywhere else nothing changes.
    """
    st.html(
        f"""<script data-attempt="{attempt}">
        requestAnimationFrame(() => {{
            if (window.matchMedia("{TOUCH_QUERY}").matches
                && document.querySelector('[data-mb-numpad][data-mb-prefix="{prefix}"]')) return;
            document.querySelector(".st-key-{prefix}answer input")?.focus();
        }});
        </script>""",
        unsafe_allow_javascript=True,
    )
