# 023 – The numpad everywhere you calculate on a phone

Source: `docs/product-brief.md` (no rule changes). Requested by Adrian on
2026-12-13 after 022 worked on his iPhone: "whenever I have to calculate on the
phone I want to work with the automatic numpad and not the iPhone keyboard".
Builds on 022 (Tests numpad), 018 (late-click guard) and 021.

## Why
On a phone the Tests screen now has our own numpad with automatic submit, and
it works well. Every other screen where a number is typed still opens the
native keyboard: Trainer sessions, Tricks and Textbook practice, Number Chain
and both Sudokus. The experience should be the same everywhere.

## What

### Where the numpad appears (touch devices only, as in 022)
| Screen | Field | Submit |
|---|---|---|
| Tests (022, unchanged) | `answer` | `submit` |
| Trainer session | `tr_answer` | `tr_submit` |
| Tricks practice | `kn_answer` | `kn_submit` |
| Textbook practice (not for multiple-choice tasks) | `tb_answer` | `tb_submit` |
| Number Chain (answer phase) | `chain_answer` | `chain_submit` |
| Mini Sudoku and Sudoku | the selected empty cell | that cell's own commit |

Magic Square and Number Hunt already use their own buttons and do not open a
keyboard; they stay as they are. Setup screens (e.g. the Trainer's number of
tasks) are settings, not calculating, and stay as they are.

Desktop and laptops stay exactly as now, as in 022.

### Keys depend on the answer
Digits 1–9 in three rows (7 8 9 / 4 5 6 / 1 2 3) as in 022. The bottom row is
`[left key] 0 ⌫`, where the left key depends on what the answer can contain
(measured on 300 generated tasks per Trainer topic and level and on every
trick and article):

| Answer | Left key | Submit button | Automatic submit |
|---|---|---|---|
| Whole number (Tests, Tricks, Trainer, Textbook, Number Chain) | OK | hidden, OK replaces it | at the answer's digit count |
| Decimal or money (Trainer, Textbook) | `.` | stays visible under the keys | at the digit count of the answer as shown (`14.8` → 3, `€10.20` → 4) |
| Fraction (Trainer) | `/` | stays visible | at the digit count (`13/9` → 3) |
| Can be negative (Textbook B2, C1, C4) | `−` next to OK or `.` (two half-width keys) | as above | the minus does not count as a digit |
| Estimate (Textbook E1, E2) | OK | hidden | **off** – a good estimate can have another digit count |

- `.` is accepted once, not after `/`; typed first it becomes `0.`.
- `/` is accepted once, not first and not after `.`.
- `−` toggles a minus sign at the front at any time. The field gets the ASCII
  `-`, which every answer parser accepts.
- No Trainer answer is ever negative, so the Trainer never shows `−`. Tricks
  answers are whole and never negative.
- Only the digit count reaches the browser, never the answer.

### Sudoku
- Keys `1`–`size` only (Mini Sudoku 1–6, Sudoku 1–9), same style, no bottom row.
- On touch devices the grid's empty cells never open the keyboard (`readonly`,
  `inputmode="none"`). Tapping an empty cell selects it (highlighted); the first
  empty cell is selected when none is.
- A digit fills the selected cell and commits it at once, exactly like typing
  it and pressing Enter today (the existing `on_cell` rules decide: right,
  wrong with a life lost, or ignored).

### Always reachable
Where the screen is taller than the phone (Number Chain with its rules above,
Sudoku 9 × 9), a numpad that appears below the fold is scrolled into view
once, so every key can be tapped without scrolling first.

### Only the typed number in the field (iPhone review)
Adrian found the field's hint ("Whole number", "Decimal, e.g. 12.5", ...)
irritating next to the numpad. On touch devices with a numpad the hint is not
shown; the field shows only what is typed. Laptops keep their hint.

### Same as in 022
Native value setter + `input` event, the lock until the next task arrives
(`data-mb-attempt`), the kept answer shown until then, no 300 ms delay, no
zoom, no text selection, reduced motion, `answer_focus` skipped on touch
devices with a numpad, the tab bar hidden while a numpad is on screen, the
compact layout. One script, one stylesheet section.

### Late clicks (as 018 for Tests)
Automatic submit makes a tap at the very end of a session more likely, so the
callbacks that were missing the 018 guard get it:
- Trainer `_on_submit`, `_on_skip`, `_on_abort` do nothing unless a session is
  running.
- Practice `on_submit`, `on_skip`, `on_choice` do nothing unless a round is
  running.
- Number Chain `on_chain_submit` does nothing unless a chain is waiting for its
  answer.

### Code
- `ui_components.numpad_html(prefix, digits, attempt, left=("ok",),
  auto_submit=True)`: Tests' markup is unchanged; `left` picks the bottom-left
  key(s); `auto_submit=False` leaves out `data-mb-digits`. With OK the wrapper
  has `data-mb-ok`.
- `ui_components.cell_numpad_html(size, attempt)` for Sudoku
  (`data-mb-target="cell"`).
- `answer_form(..., numpad_digits, attempt, numpad_left, numpad_auto)`.
- `trainer_ui.numpad_for(task)` and `textbook_ui.numpad_for(task)` decide the
  keys; `practice_ui.Practice` takes a `numpad` function.

## Changes to earlier specs
022 limited the numpad to Tests, and one 022 test checked that only `app.py`
asks for a numpad. That test now checks the screens of this spec instead.

## Out of scope
Magic Square and Number Hunt (already button-based), setup screens, the
desktop layout, any rule, label or saving change.

## Done when
- **Markup:** each left-key variant gives the right bottom row; two left keys
  share one cell; `auto_submit=False` has no digit count; Sudoku keys are
  1–size with `data-mb-target="cell"`.
- **Key choice:** for every Trainer topic and level the keys and digit count fit
  the generated answers (`.`, `/`, never `−`); Textbook decimals get `.`,
  estimates no automatic submit, choice tasks no numpad; the articles marked as
  possibly negative are exactly the ones whose generated answers can be
  negative.
- **Screens (AppTest):** a Trainer session, a Tricks round, a Textbook round,
  a Number Chain answer and a Sudoku game each draw their numpad with the right
  prefix, digit count and attempt; multiple-choice tasks draw none.
- **Late clicks:** a submit or skip that arrives after a Trainer session or a
  practice round has ended, and a chain answer that arrives after the chain
  was answered, raise nothing and change nothing.
- **Script and style:** the new keys, the Sudoku cell target with its commit,
  the half-width keys, the selected cell, the kept answer for every field.
- **Browser (375 × 667 and 390 × 844, touch emulation):** each screen shows the
  numpad, the keyboard stays closed, typing, the special keys and automatic
  submit work, desktop is unchanged.
- `uv run pytest` passes; output and changed files listed.
