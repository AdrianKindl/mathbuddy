# 022 – Tests: our own numpad on phones and tablets

Source: `docs/product-brief.md` MB02–MB04 and MB R3–R5 (no rule changes).
Requested by Adrian on 2026-12-05. Builds on 016 (one running fragment),
018 (late-click guard) and 020/021 (browser-only features in `design.js`).

## Why
On a phone the native keyboard is slow for a 60-second test: it opens and
closes, covers the task, needs a switch to the number layout on some phones,
and every answer needs an extra tap on "Return". Good scores are almost
impossible. Number-trainer apps solve this with a big on-screen numpad that
is always there. Mathbuddy should do the same on touch devices, in our design,
without making anything slower and without changing anything on a laptop.

## What

### Where it appears
- Only on the **running Tests screen** (`render_running`, `app.py`).
- Only on **touch devices**: the browser media query
  `(hover: none) and (pointer: coarse)` – the same query in `design.css`
  and `design.js`. A laptop with a mouse (also one with a touch screen) does
  not match it and stays **exactly** as it is now, including the focus
  behaviour and the green / red flash.
- Inside the answer form, directly under the answer field, so the order on a
  phone is: timer, task card, answer field, numpad, Skip, Abort test.

### The numpad (markup from `ui_components.py`, behaviour in `design.js`)
- A 3 × 4 grid: `7 8 9 / 4 5 6 / 1 2 3 / OK 0 ⌫` (changed after the iPhone
  test on 2026-12-05, see "Review on a real iPhone" below).
- The markup is plain HTML from a new function
  `ui_components.numpad_html(prefix, digits, attempt)`, drawn with `st.html`
  by `answer_form(..., numpad_digits=…, attempt=…)` inside the form. Twelve
  `<button type="button">`s with `data-mb-key` = `"0"`–`"9"`, `"back"`, `"ok"`;
  `⌫` has the label "Delete last digit", OK "Submit answer".
- The wrapper carries `data-mb-numpad`, `data-mb-prefix` (`""` for Tests, so
  the field is `.st-key-answer`), `data-mb-digits` and `data-mb-attempt`.
  It never contains the answer itself.
- `prefix` keeps it reusable: Trainer or practice screens could pass their
  own prefix later (they also need a decimal point, a minus or a fraction
  slash – out of scope here).
- No Streamlit buttons: a tap never causes a server rerun. Only OK and the
  automatic submit send the answer, exactly like Enter does today.

### What a tap does (`design.js`, browser only)
- **Digit:** appends the digit to the existing answer field
  (`.st-key-{prefix}answer input`) with the native value setter and an
  `input` event that bubbles, so Streamlit registers the value as if typed.
  The field never takes more digits than `data-mb-digits`.
- **⌫:** removes the last digit. On an empty field it does nothing.
- **OK:** clicks the form's Submit button (`.st-key-{prefix}submit button`),
  which is what Enter does today. An empty or non-number field is therefore
  "ignored" with the hint "Numbers only, e.g. 4250", unchanged (MB R3).
- **Automatic submit:** as soon as the field holds as many digits as
  `data-mb-digits`, the answer is submitted as with OK. `data-mb-digits` is
  the number of digits of the current task's correct answer
  (`len(str(abs(answer)))`); in Tests every answer is a whole number ≥ 1, so
  no minus sign is needed. Only this count reaches the browser, never the
  answer.
- **No double answers:** after a submit the keys are locked until the next
  task arrives (`data-mb-attempt` changes – every answer, skip and ignored
  input raises the attempt), or for at most 1.5 s, so taps during the server
  round trip cannot land in the next task's field or be lost.
- Keys react on `pointerdown` (instant), call `preventDefault()` (no focus,
  no keyboard, no ghost click, no text selection) and show a short pressed
  state.
- The listener is bound **once** on the app's document, delegated and in the
  capture phase, like the logo easter egg (021), so it works however often
  Streamlit redraws the numpad.

### The native keyboard stays closed (touch devices only)
- `design.js` gives the answer field `inputmode="none"` and `readonly` while
  the numpad is shown, so tapping the field never opens the keyboard.
- `answer_focus` does not focus the field on touch devices (same media
  query); on a laptop it focuses exactly as now.

### Look and feel (`design.css`)
- Our purple glass style with the existing tokens (`--mb-primary`, glass
  background, border, shadow), light and dark theme, big rounded keys at
  least 52 px high, OK in the primary colour, ⌫ quieter.
- `touch-action: manipulation` (no 300 ms delay, no double-tap zoom),
  `user-select: none`, `-webkit-tap-highlight-color: transparent`.
- `prefers-reduced-motion`: the pressed state only changes colour, no scale.
- Outside the touch media query the numpad and its element container are
  `display: none`, so the desktop layout has no extra gap.

### Fit on a small phone (375 × 667) without scrolling
While the numpad is shown (`.stApp:has([data-mb-numpad])`, touch devices only):
- the form's Submit button is hidden – OK does the same;
- the spacing of timer, task card and answer field is tightened;
- **the phone tab bar is hidden during the test** (switching sections during
  a test already ends it unsaved; "Abort test" stays the way out). It comes
  back as soon as the test ends. → **Decision 3 below.**
- Nothing covers the keys: the Streamlit toolbar is hidden on phones already
  (`design.css`, up to 1100 px), the top bar is above the task card, and the
  tab bar is hidden.

### Unchanged
`runs.py` and the 60-second rule (MB R4, enforced on the server), MB R3
(ignored input), MB R5, the flash, Skip and Abort test, the 016 fragment, the
018 late-click guard, Trainer, Tricks, Textbook, Games, and every existing test.

## Review on a real iPhone (2026-12-05)
Adrian tried it on an iPhone. Automatic submit works well. Two changes, after
a number-trainer app he showed as the model:
- **Calmer numpad, the model's layout and size:** no glass panel around the
  keys; twelve flat, pill-shaped keys in 3 columns with even gaps; digits in a
  regular (not bold) weight; neutral key colour from the theme's text colour,
  so light and dark both work. Bottom row `OK 0 ⌫`: OK on the left, tinted in
  our primary colour (where the model has its decimal comma), ⌫ on the right,
  tinted red.
- **The whole answer stays visible:** with two or more digits the player only
  saw the first digit, because the form clears the field the moment the answer
  is sent. Now the submitted number stays shown over the field (drawn by CSS
  from a `data-mb-echo` attribute, it never takes a tap) until the next task
  arrives, together with the green or red flash.

## Decisions for the review
1. **Automatic submit** is included as requested. Exposing the digit count
   tells the browser how long the answer is – nothing more. If you prefer
   "OK only", the bullet and its tests are removed.
2. **Inside the form:** the numpad is drawn inside the answer form (between
   the field and Skip) rather than after it, so Skip sits under the keys.
   On a laptop the block is invisible and takes no space.
3. **Hiding the phone tab bar during a running test** is needed to fit
   375 × 667 without scrolling (budget: top bar 52 + timer 60 + task card 84
   + field 52 + keys 4×52 + 3×8 = 232 + Skip 46 + Abort 36 + gaps ≈ 640 px).
   Alternative: keep the tab bar and allow a small scroll on very small phones.
4. **Hardware keyboards on tablets:** with `readonly` a keyboard attached to a
   touch tablet cannot type during a test; the numpad is the way to answer.
5. **Real iPhone check:** the browser pane can emulate a phone size but not
   the iOS keyboard. A team member checks the keyboard stays closed on a real
   iPhone (Safari) before merging.

## Out of scope
Trainer, Tricks and Textbook practice, Number Chain (they need decimals,
minus signs or fractions). Haptic feedback, sounds, key-press animations
beyond the pressed state, changing any rule or label, the desktop layout.

## Done when
- **Markup:** `numpad_html` returns twelve `type="button"` keys in the order
  7 8 9 4 5 6 1 2 3 OK 0 ⌫ with their `data-mb-key`, labels for ⌫ and OK, the
  prefix, digit count and attempt, no script and no answer. A digit count
  below 1 raises `ValueError`.
- **Screens (AppTest):** the running Tests screen draws exactly one numpad,
  inside the answer form, with `data-mb-digits` equal to the digit count of
  the current answer and `data-mb-attempt` equal to `state.attempt`; after an
  answer both follow the new task. The Tests select and result screens and
  the Trainer, Tricks and Textbook screens draw no numpad. The answer form
  still has the field, Submit and Skip.
- **Script (`design.js`):** one delegated capture-phase listener bound once
  (`__mbNumpadBound`); the touch media query; native value setter + bubbling
  `input` event; ⌫; OK clicks the Submit button; automatic submit at
  `data-mb-digits`; the lock on `data-mb-attempt` with a 1.5 s fallback;
  `inputmode="none"` and `readonly` only on touch devices; `pointerdown` with
  `preventDefault()`.
- **Shown answer:** after a submit the script puts the submitted number in
  `data-mb-echo` on the field's frame, `design.css` draws it over the field,
  and the script removes it when `data-mb-attempt` changes.
- **Focus:** `answer_focus` keeps focusing on a laptop and skips it on touch
  devices.
- **Style (`design.css`):** hidden outside the touch media query; inside it a
  3-column grid, keys ≥ 52 px, `touch-action: manipulation`,
  `user-select: none`; the reduced-motion rule; Submit and the tab bar hidden
  only while the numpad is shown; no rule Streamlit would drop and no nested
  `:has()` (existing design tests).
- **Untouched:** `runs.py` and all existing tests pass unchanged.
- **Browser check (laptop width):** layout, focus after every answer and the
  flash are as before; the numpad is not visible.
- **Browser check (375 × 667, touch emulation):** all keys, Skip and Abort are
  visible without scrolling and not covered (checked with
  `document.elementFromPoint` on every key); digits, ⌫, OK, automatic submit,
  the hint for an empty OK, the flash, Skip and Abort work; the field is
  `readonly` with `inputmode="none"` and does not get focus; a tap at 0 s
  shows no error (018).
- **Real iPhone (manual, Decision 5):** the keyboard never opens during a test.
- `uv run pytest` passes; the output and the changed files are listed.
