// Mathbuddy design layer (spec 777): small moments on top of design.css.
// It only adds data-mb-* attributes and its own elements (confetti canvas,
// "+1"); it never changes what Streamlit shows, so the app works without it.
(() => {
  const VERSION = "777-2";
  if (window.__mathbuddyDesign === VERSION) return;
  window.__mathbuddyDesign = VERSION;

  const doc = document;
  const root = doc.documentElement;

  // On Streamlit Cloud the app runs inside a frame, and the page around it puts
  // two round buttons in the bottom right corner. The CSS lifts the phone tab
  // bar above them.
  let embedded = true;
  try {
    embedded = window.self !== window.top;
  } catch (error) {
    embedded = true;
  }
  if (embedded) root.dataset.mbEmbedded = "true";
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

  // Streamlit reuses page elements for new content, so every mark is checked
  // again on every change and removed where it no longer fits.
  function flag(element, name, on) {
    if (on === name in element.dataset) return;
    if (on) element.dataset[name] = "";
    else delete element.dataset[name];
  }
  function unflag(selector, name, fits) {
    doc.querySelectorAll(selector).forEach((element) => {
      if (!element.matches(fits)) flag(element, name, false);
    });
  }

  // --- Light or dark: follow the colours Streamlit actually uses ---
  function brightness(color) {
    const parts = (color || "").match(/[\d.]+/g);
    if (!parts || parts.length < 3) return 0;
    const [r, g, b] = parts.map(Number);
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  }
  function syncTheme() {
    const app = doc.querySelector(".stApp");
    if (!app) return;
    const theme = brightness(getComputedStyle(app).color) > 0.6 ? "dark" : "light";
    if (root.dataset.mbTheme !== theme) root.dataset.mbTheme = theme;
  }

  // --- A maths symbol for every operation, number type and topic ---
  const GLYPHS = {
    Addition: "+",
    Subtraction: "−",
    Multiplication: "×",
    Division: "÷",
    Random: "?",
    Percentage: "%",
    Square: "x²",
    "Square root": "√",
    "Square numbers": "x²",
    "Natural numbers": "ℕ",
    Decimals: ".5",
    "Large numbers": "10⁶",
    Money: "€",
    Fractions: "½",
    "Word problems": "Aa",
    "Mixed tasks": "±",
    "Digit sums": "Σ",
    "Rule of three": "∝",
    Equations: "x=",
    "Chain calculations": "→",
    "Fun with fractions": "⅔",
    Basics: "1+1",
    "Case interview": "€%",
    "Estimating & rounding": "≈",
  };
  function glyphFor(text) {
    const name = (text || "").replace(/\s*\(\d+\)\s*$/, "").trim();
    return GLYPHS[name];
  }
  const GLYPH_BUTTONS =
    '[data-testid="stButtonGroup"] button[data-variant="pills"],' +
    '[class*="st-key-kn_category_"] button, [class*="st-key-tb_category_"] button';
  function tagGlyphs() {
    unflag("[data-mb-glyph]", "mbGlyph", GLYPH_BUTTONS);
    doc.querySelectorAll(GLYPH_BUTTONS).forEach((button) => {
      const glyph = glyphFor(button.textContent);
      if (!glyph) flag(button, "mbGlyph", false);
      else if (button.dataset.mbGlyph !== glyph) button.dataset.mbGlyph = glyph;
    });
  }

  // --- Cards: st.container(border=True) has a border, other containers do not ---
  const CARD_PLACES = '[data-testid="stMain"] [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]';
  function tagCards() {
    unflag("[data-mb-card]", "mbCard", CARD_PLACES);
    unflag("[data-mb-example]", "mbExample", CARD_PLACES);
    doc.querySelectorAll(CARD_PLACES).forEach((block) => {
      const card = parseFloat(getComputedStyle(block).borderTopWidth) > 0;
      flag(block, "mbCard", card);
      const caption = card && block.querySelector('[data-testid="stCaptionContainer"]');
      flag(block, "mbExample", !!caption && caption.textContent.trim().startsWith("Example task"));
    });
  }

  function tagEmptyCells() {
    unflag("[data-mb-empty]", "mbEmpty", '[data-testid="stTable"] tbody td');
    doc.querySelectorAll('[data-testid="stTable"] tbody td').forEach((cell) => {
      flag(cell, "mbEmpty", cell.textContent.trim() === "–");
    });
  }

  // --- Tests: the seconds left as a ring that empties ---
  const timers = new WeakMap();
  function seconds(text) {
    const value = (text || "").trim();
    if (/^\d+$/.test(value)) return Number(value);
    const clock = value.match(/^(\d+):(\d{2})$/);
    return clock ? Number(clock[1]) * 60 + Number(clock[2]) : null;
  }
  function tagTimer() {
    const top = doc.querySelector("[data-mb-topbar]");
    const full = Number(top && top.dataset.mbTestSeconds) || 60;
    unflag("[data-mb-timer]", "mbTimer", '[data-testid="stMetric"]');
    unflag("[data-mb-urgent]", "mbUrgent", '[data-testid="stMetric"]');
    doc.querySelectorAll('[data-testid="stMain"] [data-testid="stMetric"]').forEach((metric) => {
      const label = metric.querySelector('[data-testid="stMetricLabel"]');
      const isTimer =
        !!label && label.textContent.trim() === "Time left" && !metric.closest('[data-testid="stHorizontalBlock"]');
      flag(metric, "mbTimer", isTimer);
      if (!isTimer) {
        flag(metric, "mbUrgent", false);
        return;
      }
      const value = seconds(metric.querySelector('[data-testid="stMetricValue"]')?.textContent);
      if (value === null) return;
      const state = timers.get(metric) || { max: Math.max(full, value), last: value };
      if (value > state.last) state.max = Math.max(full, value); // a new run started
      state.last = value;
      timers.set(metric, state);
      metric.style.setProperty("--mb-p", Math.max(0, Math.min(1, value / state.max)).toFixed(4));
      flag(metric, "mbUrgent", value <= 10);
    });
  }

  // --- A new task pops in ---
  const HERO =
    '[data-testid="stElementContainer"]:has(> [data-testid="stHeading"]):has(+ [data-testid="stLayoutWrapper"] > [data-testid="stForm"]) > [data-testid="stHeading"],' +
    '[data-testid="stElementContainer"]:has(> [data-testid="stHeading"]):has(+ [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] [class*="choice_"]) > [data-testid="stHeading"]';
  const COUNTDOWN = '.stApp:has(.st-key-cancel, .st-key-tr_cancel) [data-testid="stMain"] [data-testid="stHeading"] h2';
  const POPPING = [HERO, COUNTDOWN, ".chain-big", '[data-mb-timer] [data-testid="stMetricValue"]'].join(",");
  const texts = new WeakMap();
  function replay(element, attribute) {
    element.removeAttribute(attribute);
    void element.offsetWidth; // restart the animation
    element.setAttribute(attribute, "");
    clearTimeout(element.__mbTimeout);
    element.__mbTimeout = setTimeout(() => element.removeAttribute(attribute), 650);
  }
  function popChanged() {
    let elements;
    try {
      elements = doc.querySelectorAll(POPPING);
    } catch (error) {
      return; // a browser without :has()
    }
    elements.forEach((element) => {
      const text = element.textContent;
      const before = texts.get(element);
      texts.set(element, text);
      if (before !== undefined && before !== text && !element.matches('[data-mb-timer] [data-testid="stMetricValue"]')) {
        replay(element, "data-mb-pop");
      }
    });
  }
  function hero() {
    try {
      return doc.querySelector(HERO);
    } catch (error) {
      return null;
    }
  }

  // --- Confetti ---
  const COLORS = ["#6c47ff", "#a04bff", "#ff7a59", "#ffc53d", "#12b886", "#2f80ed", "#ff6b8b"];
  let canvas = null;
  let context = null;
  let pieces = [];
  let frame = 0;
  function resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(innerWidth * ratio);
    canvas.height = Math.round(innerHeight * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
  }
  function launch({ x, y, angle = -90, spread = 60, count = 80, power = 1 }) {
    if (calm.matches || doc.hidden) return;
    if (!canvas) {
      canvas = doc.createElement("canvas");
      canvas.className = "mb-confetti";
      canvas.setAttribute("aria-hidden", "true");
      doc.body.appendChild(canvas);
      context = canvas.getContext("2d");
      addEventListener("resize", resize);
    }
    if (!canvas.isConnected) doc.body.appendChild(canvas);
    resize();
    for (let i = 0; i < count; i += 1) {
      const direction = ((angle + (Math.random() - 0.5) * spread * 2) * Math.PI) / 180;
      const speed = (7 + Math.random() * 9) * power;
      pieces.push({
        x,
        y,
        vx: Math.cos(direction) * speed,
        vy: Math.sin(direction) * speed,
        gravity: 0.28 + Math.random() * 0.12,
        size: 6 + Math.random() * 7,
        spin: Math.random() * Math.PI,
        turn: (Math.random() - 0.5) * 0.35,
        wobble: Math.random() * 10,
        color: COLORS[i % COLORS.length],
        round: Math.random() < 0.3,
        age: 0,
        life: 80 + Math.random() * 60,
      });
    }
    if (!frame) frame = requestAnimationFrame(draw);
  }
  // Time based, so confetti looks the same on 60 Hz and 120 Hz screens.
  let last = 0;
  function draw(now) {
    const step = last ? Math.min(3, (now - last) / 16.7) : 1;
    last = now;
    context.clearRect(0, 0, innerWidth, innerHeight);
    pieces = pieces.filter((piece) => piece.age < piece.life && piece.y < innerHeight + 40);
    for (const piece of pieces) {
      piece.age += step;
      const drag = Math.pow(0.984, step);
      piece.vx *= drag;
      piece.vy = piece.vy * drag + piece.gravity * step;
      piece.x += (piece.vx + Math.sin((piece.age + piece.wobble) / 7) * 0.6) * step;
      piece.y += piece.vy * step;
      piece.spin += piece.turn * step;
      context.save();
      context.globalAlpha = Math.max(0, Math.min(1, (piece.life - piece.age) / 25));
      context.translate(piece.x, piece.y);
      context.rotate(piece.spin);
      context.fillStyle = piece.color;
      if (piece.round) {
        context.beginPath();
        context.arc(0, 0, piece.size / 2.6, 0, Math.PI * 2);
        context.fill();
      } else {
        const height = (piece.size / 2) * Math.abs(Math.cos(piece.spin * 2)) + 1.5;
        context.fillRect(-piece.size / 2, -piece.size / 4, piece.size, height);
      }
      context.restore();
    }
    if (pieces.length) {
      frame = requestAnimationFrame(draw);
    } else {
      frame = 0;
      last = 0;
      context.clearRect(0, 0, innerWidth, innerHeight);
    }
  }
  function celebrate() {
    launch({ x: innerWidth * 0.12, y: innerHeight + 10, angle: -62, spread: 22, count: 90, power: 1.25 });
    launch({ x: innerWidth * 0.88, y: innerHeight + 10, angle: -118, spread: 22, count: 90, power: 1.25 });
    setTimeout(() => launch({ x: innerWidth / 2, y: innerHeight * 0.3, angle: -90, spread: 100, count: 70, power: 0.8 }), 260);
  }
  function cheer() {
    launch({ x: innerWidth / 2, y: innerHeight * 0.32, angle: -90, spread: 70, count: 70, power: 0.85 });
  }

  // Celebrate once when a win or a result appears, not on every rerun.
  const BIG = /^(New highscore!|You solved it!|You found it!)/;
  const SMALL = /^(Right!|Time's up|Training finished|Practice finished)/;
  let shown = new Set();
  let ready = false;
  function celebrations() {
    const now = new Set();
    unflag("[data-mb-win]", "mbWin", '[data-testid="stAlert"]');
    doc.querySelectorAll('[data-testid="stMain"] :is([data-testid="stAlert"], [data-testid="stHeading"])').forEach((element) => {
      const text = element.textContent.trim();
      if (element.matches('[data-testid="stAlert"]')) flag(element, "mbWin", BIG.test(text));
      if (BIG.test(text) || SMALL.test(text)) now.add(text.slice(0, 80));
    });
    if (ready) {
      const fresh = [...now].filter((text) => !shown.has(text));
      if (fresh.some((text) => BIG.test(text))) celebrate();
      else if (fresh.length) cheer();
    }
    shown = now;
    ready = true;
  }

  // --- Right or wrong: react to the green / red flash of the answer field ---
  const seenStyles = new WeakSet();
  function plusOne() {
    if (calm.matches) return;
    const field = doc.querySelector('[data-testid="stForm"] [data-testid="stTextInputRootElement"]');
    const box = (field || hero() || doc.body).getBoundingClientRect();
    const plus = doc.createElement("div");
    plus.className = "mb-plus";
    plus.textContent = "+1";
    plus.setAttribute("aria-hidden", "true");
    plus.style.left = `${box.left + box.width / 2}px`;
    plus.style.top = `${box.top - 6}px`;
    doc.body.appendChild(plus);
    setTimeout(() => plus.remove(), 950);
    launch({ x: box.left + box.width / 2, y: box.top + 8, angle: -90, spread: 55, count: 16, power: 0.55 });
  }
  function onStyle(style) {
    if (seenStyles.has(style)) return;
    seenStyles.add(style);
    const css = style.textContent || "";
    if (!/flash-\d+/.test(css)) return;
    const answer = css.includes('answer [data-testid="stTextInputRootElement"]');
    if (css.includes("22, 163, 74")) {
      if (answer) plusOne();
    } else if (css.includes("220, 38, 38")) {
      const card = answer ? hero() : null;
      if (card && !calm.matches) replay(card, "data-mb-shake");
      if (navigator.vibrate) {
        try {
          navigator.vibrate(35);
        } catch (error) {
          /* not allowed here */
        }
      }
    }
  }
  doc.querySelectorAll("style").forEach((style) => seenStyles.add(style)); // older than this script

  // --- Top bar: greeting by the time of day, avatar opens the account panel ---
  function greet() {
    const hour = new Date().getHours();
    const text = hour < 5 ? "Up late?" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    doc.querySelectorAll("[data-mb-greet]").forEach((element) => {
      if (element.textContent !== text) element.textContent = text;
    });
    const top = doc.querySelector("[data-mb-topbar]");
    const sidebar = doc.querySelector('[data-testid="stSidebarUserContent"]');
    if (top && sidebar && sidebar.dataset.mbInitial !== top.dataset.mbInitial) {
      sidebar.dataset.mbInitial = top.dataset.mbInitial;
    }
  }
  doc.addEventListener("click", (event) => {
    const account = event.target.closest && event.target.closest("[data-mb-account]");
    if (!account) return;
    const open = doc.querySelector('[data-testid="stExpandSidebarButton"]');
    if (open) open.click();
    else doc.querySelector('[data-testid="stSidebarCollapseButton"] button')?.click();
  });

  // --- Easter egg (spec 020): the logo hiccups out an equation ---
  // Browser only: nothing is sent to the server. The equations float above the
  // page with pointer-events: none, so they never block clicks or typing.
  const HICCUPS = [
    "7 × 8 = 56", "12 + 9 = 21", "81 ÷ 9 = 9", "15² = 225", "6 × 7 = 42",
    "9 × 9 = 81", "25 × 4 = 100", "144 ÷ 12 = 12", "√144 = 12", "√81 = 9",
    "13² = 169", "100 − 37 = 63", "48 ÷ 6 = 8", "11 × 11 = 121", "250 + 750 = 1000",
    "1000 − 1 = 999", "12 × 12 = 144", "63 ÷ 7 = 9", "17 + 25 = 42", "3 × 14 = 42",
    "16 × 16 = 256", "99 + 1 = 100", "56 ÷ 8 = 7", "8 × 125 = 1000", "20² = 400",
  ];
  const HICCUP_MAX = 8;
  const HICCUP_MS = 1500;
  let hiccups = [];
  let lastHiccup = -1;
  function hiccup(brand) {
    const logo = brand.querySelector(".mb-logo") || brand;
    replay(logo, "data-mb-hiccup");
    let index = Math.floor(Math.random() * HICCUPS.length);
    if (index === lastHiccup) index = (index + 1) % HICCUPS.length;
    lastHiccup = index;

    while (hiccups.length >= HICCUP_MAX) hiccups.shift().remove();
    const box = logo.getBoundingClientRect();
    const start = box.top + box.height * 0.35;
    const bubble = doc.createElement("div");
    bubble.className = "mb-hiccup";
    bubble.textContent = HICCUPS[index];
    bubble.setAttribute("aria-hidden", "true");
    bubble.style.left = `${box.left + box.width * 0.55}px`;
    bubble.style.top = `${start}px`;
    bubble.style.setProperty("--mb-rise", `${-Math.max(24, Math.min(60, start - 6))}px`);
    bubble.style.setProperty("--mb-drift", `${Math.round(10 + Math.random() * 40)}px`);
    doc.body.appendChild(bubble);
    hiccups.push(bubble);
    const done = () => {
      bubble.remove();
      hiccups = hiccups.filter((other) => other !== bubble);
    };
    bubble.addEventListener("animationend", done, { once: true });
    setTimeout(done, HICCUP_MS + 200); // also when the tab hides the animation
  }
  // One delegated listener on the app's document, bound once (spec 021). It
  // works whenever the logo appears and however often Streamlit redraws it.
  // Capture phase: it runs before any element on the way can stop the click.
  const BRAND = "[data-mb-topbar] .mb-brand";
  const INTERACTIVE = 'button, a, input, textarea, select, [role="button"], [data-testid="stSidebar"]';
  function brandFor(event) {
    const path = event.composedPath ? event.composedPath() : [];
    for (const node of path) {
      if (node.nodeType === 1 && node.matches(BRAND)) return node;
    }
    const target = event.target;
    const hit = target && target.closest && target.closest(BRAND);
    if (hit) return hit;
    // Something see-through lies on top of the logo: decide by position,
    // unless the click is meant for a button, field or the account panel.
    if (target && target.closest && target.closest(INTERACTIVE)) return null;
    for (const brand of doc.querySelectorAll(BRAND)) {
      const box = brand.getBoundingClientRect();
      if (event.clientX >= box.left && event.clientX <= box.right &&
          event.clientY >= box.top && event.clientY <= box.bottom) return brand;
    }
    return null;
  }
  if (!doc.__mbHiccupBound) {
    doc.__mbHiccupBound = true;
    // Keep the cursor where it is (e.g. in the answer field) when the logo is clicked.
    doc.addEventListener("mousedown", (event) => {
      if (brandFor(event)) event.preventDefault();
    }, true);
    doc.addEventListener("click", (event) => {
      const brand = brandFor(event);
      if (brand) hiccup(brand);
    }, true);
  }

  // --- Numpad (spec 022): our own keys for the running test on touch devices ---
  // Browser only: a tap never reruns the app. A digit goes into Streamlit's
  // answer field as if it was typed; OK, or the answer's last digit, presses
  // Submit, which is what Enter does. The server still decides everything.
  const touch = window.matchMedia("(hover: none) and (pointer: coarse)");
  const setFieldValue = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
  const NUMPAD_UNLOCK_MS = 1500;
  let lockedAttempt = null; // after a submit: the attempt whose task was answered
  let lockedUntil = 0;
  let echoAttempt = null; // the attempt whose answer is still shown in the field

  // Sudoku (spec 023): the numpad fills the selected empty cell of the grid.
  const CELLS = ".st-key-sudoku_grid input";
  let selectedCell = null;
  let selectedIndex = 0;
  function selectCell(field) {
    doc.querySelectorAll(".mb-selected").forEach((box) => box.classList.remove("mb-selected"));
    selectedCell = field;
    const box = field && field.closest('[data-testid="stTextInputRootElement"]');
    if (box) box.classList.add("mb-selected");
  }
  function cellField() {
    if (!selectedCell || !selectedCell.isConnected) {
      // A right number turns its cell into text: the next empty cell takes its place.
      const cells = [...doc.querySelectorAll(CELLS)];
      selectCell(cells[Math.min(selectedIndex, cells.length - 1)] || null);
    }
    return selectedCell;
  }
  function numpadField(pad) {
    if (pad.dataset.mbTarget === "cell") return cellField();
    const prefix = pad.dataset.mbPrefix || "";
    return doc.querySelector(`.st-key-${prefix}answer input`);
  }
  function numpadType(field, text) {
    setFieldValue.call(field, text); // React only notices a value from the native setter
    field.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function numpadSubmit(pad) {
    const prefix = pad.dataset.mbPrefix || "";
    const submit = doc.querySelector(`.st-key-${prefix}submit button`);
    if (!submit) return;
    // Until the next task arrives (a new attempt), taps would land in the old
    // task's field and be cleared, so the keys wait – for at most 1.5 s.
    lockedAttempt = pad.dataset.mbAttempt;
    lockedUntil = Date.now() + NUMPAD_UNLOCK_MS;
    // The form empties the field as it sends. The whole number stays visible
    // over the field (design.css draws data-mb-echo) until the next task arrives.
    const field = numpadField(pad);
    const box = field && field.closest('[data-testid="stTextInputRootElement"]');
    if (box && field.value) {
      box.setAttribute("data-mb-echo", field.value);
      echoAttempt = pad.dataset.mbAttempt;
    }
    submit.click();
  }
  function clearEcho(pad, field) {
    const box = field.closest('[data-testid="stTextInputRootElement"]');
    if (!box || !box.hasAttribute("data-mb-echo") || pad.dataset.mbAttempt === echoAttempt) return;
    box.removeAttribute("data-mb-echo");
    echoAttempt = null;
  }
  function numpadLocked(pad) {
    return pad.dataset.mbAttempt === lockedAttempt && Date.now() < lockedUntil;
  }
  function commitCell(pad, field, digit) {
    // Like typing the number and pressing Enter: the cell's own on_change decides.
    selectedIndex = [...doc.querySelectorAll(CELLS)].indexOf(field);
    lockedAttempt = pad.dataset.mbAttempt;
    lockedUntil = Date.now() + NUMPAD_UNLOCK_MS;
    numpadType(field, digit);
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true }));
  }
  function numpadPress(key) {
    const pad = key.closest("[data-mb-numpad]");
    const field = pad && numpadField(pad);
    if (!field || numpadLocked(pad)) return;
    const value = key.dataset.mbKey;
    if (pad.dataset.mbTarget === "cell") {
      if (/^\d$/.test(value)) commitCell(pad, field, value);
      return;
    }
    const current = field.value || "";
    if (value === "back") {
      if (current) numpadType(field, current.slice(0, -1));
      return;
    }
    if (value === "ok") {
      numpadSubmit(pad);
      return;
    }
    if (value === "minus") {
      // A minus sign at the front, on or off, at any time (spec 023).
      numpadType(field, current.startsWith("-") ? current.slice(1) : `-${current}`);
      return;
    }
    if (value === ".") {
      // Once, not in a fraction; typed first it becomes "0.".
      if (current.includes(".") || current.includes("/")) return;
      numpadType(field, /\d$/.test(current) ? `${current}.` : `${current}0.`);
      return;
    }
    if (value === "/") {
      // Once, after a digit, not in a decimal.
      if (current.includes("/") || current.includes(".") || !/\d$/.test(current)) return;
      numpadType(field, `${current}/`);
      return;
    }
    // A digit. Only digits count for the automatic submit, not "-", "." or "/".
    const digits = Number(pad.dataset.mbDigits) || 0;
    const typed = current.replace(/\D/g, "").length;
    if (digits && typed >= digits) return;
    numpadType(field, current + value);
    if (digits && typed + 1 >= digits) numpadSubmit(pad); // automatic submit
  }
  function pressedState(key) {
    key.classList.add("is-pressed");
    clearTimeout(key.__mbPressed);
    key.__mbPressed = setTimeout(() => key.classList.remove("is-pressed"), 140);
  }
  // Touch devices: the field shows the digits, but never opens the phone's keyboard.
  function prepareNumpad() {
    if (!touch.matches) return;
    doc.querySelectorAll("[data-mb-numpad]").forEach((pad) => {
      const cells = pad.dataset.mbTarget === "cell";
      const fields = cells ? [...doc.querySelectorAll(CELLS)] : [numpadField(pad)];
      fields.forEach((field) => {
        if (!field) return;
        if (field.getAttribute("inputmode") !== "none") field.setAttribute("inputmode", "none");
        if (!field.hasAttribute("readonly")) field.setAttribute("readonly", "");
        if (doc.activeElement === field) field.blur();
      });
      if (cells) cellField(); // always one cell selected
      else if (fields[0]) clearEcho(pad, fields[0]);
      // A numpad that appears below the fold (Number Chain, Sudoku 9 x 9) is
      // brought into view once, so every key can be reached at once (spec 023).
      if (!pad.__mbShown) {
        pad.__mbShown = true;
        if (pad.getBoundingClientRect().bottom > window.innerHeight) pad.scrollIntoView({ block: "end" });
      }
    });
  }
  if (!doc.__mbNumpadBound) {
    doc.__mbNumpadBound = true;
    // Capture phase on the document, like the logo (021): it works however
    // often Streamlit redraws the keys, and nothing on the way can stop it.
    doc.addEventListener("pointerdown", (event) => {
      // Sudoku on a touch device: tapping an empty cell selects it, no keyboard.
      const cell = event.target.closest && event.target.closest(CELLS);
      if (cell && touch.matches && doc.querySelector('[data-mb-numpad][data-mb-target="cell"]')) {
        event.preventDefault();
        selectCell(cell);
        return;
      }
      const key = event.target.closest && event.target.closest("[data-mb-numpad] [data-mb-key]");
      if (!key) return;
      event.preventDefault(); // no focus, no keyboard, no text selection
      key.__mbHandled = true;
      pressedState(key);
      numpadPress(key);
    }, true);
    // A click after that pointerdown is ignored; a click without one (a
    // screen reader, a switch control) presses the key.
    doc.addEventListener("click", (event) => {
      const key = event.target.closest && event.target.closest("[data-mb-numpad] [data-mb-key]");
      if (!key) return;
      event.preventDefault();
      if (key.__mbHandled) key.__mbHandled = false;
      else numpadPress(key);
    }, true);
  }

  // --- Run everything after Streamlit changes the page ---
  function scan() {
    syncTheme();
    tagGlyphs();
    tagCards();
    tagEmptyCells();
    tagTimer();
    popChanged();
    celebrations();
    greet();
    prepareNumpad();
  }
  let queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      try {
        scan();
      } catch (error) {
        console.warn("Mathbuddy design:", error);
      }
    });
  }
  new MutationObserver((records) => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (node.nodeType !== 1) continue;
        if (node.tagName === "STYLE") onStyle(node);
        else if (node.querySelectorAll) node.querySelectorAll("style").forEach(onStyle);
      }
    }
    // The kept answer goes as soon as the next task is there, without waiting
    // for the next animation frame (spec 022).
    if (echoAttempt !== null) {
      doc.querySelectorAll("[data-mb-numpad]").forEach((pad) => {
        const field = numpadField(pad);
        if (field) clearEcho(pad, field);
      });
    }
    schedule();
  }).observe(doc.body, { childList: true, subtree: true, characterData: true });
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", schedule);
  setInterval(syncTheme, 1500);
  schedule();
})();
