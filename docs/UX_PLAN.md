# Cash Assistant — UX & front-end plan

Written after reading `frontend/`, `backend/pages.py`, `backend/models.py` and driving the
running app (desktop 800px, mobile 375px, EN + AR/RTL) on the Green Store demo shop.

Everything below is something I saw in the running app or in the source, not a guess.

---

## 0. What is already good — don't touch it

- **The verdict block.** `Careful` at 56–88px on a full-bleed colour band is the right call.
  One word, visible from across a counter. Most finance apps bury this under a dashboard.
- **The sentence model.** Every number has a plain-language line next to it, in three
  languages, written by `model/sentences.py` rather than by an LLM. That is the product.
- **RTL.** Logical properties (`border-inline-start`, `padding-inline-end`) throughout, Arabic
  font stack swapped on `[dir=rtl]`, bidi isolation on `.money`. Properly done, rare.
- **The login screen and `shops/new`.** The strongest screens in the app — clear promise,
  real numbers, a demo door, a 3-step setup with inline help. Use these as the quality bar.
- **The `?` help pattern.** `{% help %}` renders a real `<button>` with `aria-label`. Good.

The plan below is about the 10 screens that have not caught up to those two.

---

## 1. Defects — fix these first, they are cheap and some are embarrassing

### 1.1 The app does not work offline, and it says it does  ⚠️ highest priority

`base.html:7-10` and `account/login.html:7-10` load **Google Fonts** and the **Tabler icon
webfont from jsDelivr** on every page.

The README promises *"No internet at the jury table"*. The footer on every page says
*"Your data stays on this computer."* Both are false as shipped: with no internet, Inter and
**every icon in the sidebar** fail to render; with internet, Google sees the IP address of
every page view of a privacy-first offline app.

`frontend/static/vendor/` already exists (Tesseract is vendored there properly). Do the same
for Inter (woff2, 3 weights) and a subset of Tabler icons — the app uses ~18 glyphs, not the
full 5,800-icon font. Drops the page weight too.

### 1.2 Mobile: a shop owner cannot mark a bill paid

On a 375px screen the "Coming up" table scrolls horizontally and **Paid / Edit / Delete sit
entirely off-screen to the right**. The single most frequent action in the app is unreachable
on the device the owner actually carries.

Below 860px, drop the table and render each line as a card: name + amount on the first row,
due date + "usually 2 days late" on the second, actions as a full-width row of buttons.
Same data, no horizontal scroll.

### 1.3 Delete the count-up animation on money

`app.js` animates every `.kpi b` and `.acard b` from 0 to the real value over up to 900ms.
Three problems, on a page whose whole job is to be trusted with numbers:

- For ~0.9s the app shows a **wrong number**. I screenshotted `981,100 DA` while the real
  figure was `979,754 DA`. A glance is all a shop owner gives it.
- The JS re-formats the value with its own `money()`, which **loses the server's bidi
  isolation marks**. In Arabic the card rendered `DA 980,319` — currency on the wrong side —
  while every server-rendered figure beside it read `341,752 DA`.
- It fires on every page load, including a reload after saving a sale.

Delete it. The page entrance animation already gives the arrival feeling.

### 1.4 The "example data" message appears twice, on every page

`base.html:81` renders a full-width amber banner, and `parts/title.html` renders an amber
"⚑ Example data" chip directly beneath it in the page head. Same message, twice, on all 12
pages. On mobile the pair costs about a third of the first screenful before any content.

Keep one. I'd keep the chip in the page head (quieter, tied to the title) and drop the banner
after the first page view per session, or show the banner only on the forecast page.

### 1.5 Two different delete patterns

`shops.html` has a hand-built confirm modal with inline `style=`, inline `onmouseenter`
colour swapping, and a 40-line inline `<script>`. `bills.html` uses `onsubmit="return
confirm(...)"`. The settings "wipe" uses `confirm()` too.

Pick the modal, move it to `parts/confirm.html` + a handler in `app.js`, and drive it from a
`data-confirm="…"` attribute. That deletes ~60 lines of inline script and makes destructive
actions look the same everywhere. While you're there: the modal has no Escape key handler and
no focus trap.

### 1.6 `/signup/` exists and nothing links to it

`backend/urls.py:12` routes it, `account/signup.html` exists, and no template links to it.
Either put "Create an account" under the login form, or delete the route.

### 1.7 Smaller, verified

| | |
|---|---|
| Native date inputs clip | `input[type=date]{padding-inline-end:36px}` fights the browser's own calendar button — the field reads `12/15/202`. Also the browser serves US `MM/DD/YYYY` to an Algerian audience in all three languages. |
| `.pill.danger` contrast | `#c73828` on `#fce8e5` = **4.43:1**, just under AA for 12.5px text. Darken to ~`#b0301f`. |
| The chart is mouse-only | Tooltip on `mousemove`, event markers via SVG `<title>`. No touch, no keyboard, no focusable points, no text alternative. The chart is the proof of the model and a phone user gets none of it. |
| RTL shop switcher | Truncates a Latin shop name from the left: `...reen Store (example)`. |
| Mobile nav | 12 pills in a horizontal scroller, cut mid-word at "Sales…", with no affordance that 9 more exist. |

---

## 2. Hierarchy — the forecast page says six things at once

Today `parts/answer.html` renders the verdict band and then **six identical cards** in a 3×2
grid: *When? · Lowest cash · Money missing in a bad case · Why? · What to do · Cash today*.

Three problems with that:

**It flattens the one thing that matters.** "Keep 56,753 DA aside before Thu 14 Jan" is an
*instruction*. It is rendered at the same weight as "Cash today", which is a fact the owner
already knows — they have the drawer in front of them.

**Two cards read as a contradiction.** Side by side, in this order:

> **Lowest cash** 341,752 DA — *291,752 DA above your cushion*
> **Money missing in a bad case** 56,753 DA — *to stay at your cushion of 50,000 DA*

One says you are 291k clear, the next says you are 57k short. Both are true (expected line vs
10th-percentile line) and nothing on the card says so. A shop owner concludes the app is
confused.

**Copy and data disagree.** The band says *"Enough cash expected, but the margin is thin"*
while the card beside it says *"Days at risk: 0 of 30"*.

### Proposed structure

```
┌──────────────────────────────────────────────────────┐
│  CAREFUL                                             │  verdict band, as today
│  Enough cash expected, but one bad week bites.       │
├──────────────────────────────────────────────────────┤
│  → Keep 56,753 DA aside before Thu 14 Jan            │  the action, promoted INTO the band
│    or ask Wholesaler Ahmed to wait a week   [Open]   │  as a light strip, not a tile
└──────────────────────────────────────────────────────┘

If things go normally          If things go badly
341,752 DA  lowest, 14 Jan     -6,753 DA  lowest, 14 Jan        ← one block, two columns,
291,752 above your cushion     56,753 short of your cushion       the frame stated out loud

Cash today 979,754 DA · cushion 50,000 DA · 0 of 30 days at risk  ← one quiet line, not 2 tiles
```

Three levels instead of one: **verdict → action → figures**. Same data, same endpoints, only
`parts/answer.html` and the card builder in `backend/actions.py` change.

### Navigation

Twelve links in three groups, of which **seven are jury/demo scaffolding** (Proof ×3,
Extras ×4). By sheer mass they outrank Bills and Sales, the only two pages an owner opens
daily. Suggestion: the four daily pages stay; "Proof" and "Extras" collapse into one
`More` group that is closed by default, or move to a `?`-style secondary entry. Keep the jury
route itself — just stop spending 60% of the sidebar on it.

---

## 3. Features, in order of what they'd actually be worth

### 3.1 Recurring bills — the biggest hole in the product

There is **no way to say "rent, 60,000 DA, every month, on the 1st"**. I checked: the model
*infers* intervals from history (`extras/long_term.py`, `interval_text` in
`model/sentences.py`), but a `Transaction` has only `date`, `due_date`, `status`. Nothing
repeats.

So every month the owner re-types rent, every salary, and each wholesaler delivery. Most of
them will stop. And a 30-day forecast is the ceiling, because day 31 has no known bills in it.

Add a `RecurringLine` model (`what`, `amount`, `kind`, `interval`, `day_of_month`/`weekday`,
`starts`, `ends`) that materialises `Transaction` rows forward. Two pay-offs beyond the
obvious: the forecast can stretch past 30 days, and the Long-term page stops guessing at
intervals it can be told.

UI: one checkbox in the Add form — *"Repeats"* → interval dropdown. The vocabulary already
exists in all three languages in `model/sentences.py:84-90`.

### 3.2 Defend the daily habit

The model needs 28 days of sales. The UI does nothing to protect that. Sales today is one
date field and one number — no missed-day prompt, no shortcut, no sense of whether you are
on track.

- **Catch-up row.** On open, if yesterday (or any of the last 7 days) has no entry, show it
  first: *"Sun 13 Dec — not entered yet"* with an input, before today's.
- **One-tap repeat.** "Same as last Tuesday: 5,000 DA" as a button. For a shop with steady
  takings this turns the evening ritual into one tap.
- **A completeness meter, not a streak.** `18 of 28 days entered` with the honest line the app
  already knows how to say: *"Under 28 days of sales: the forecast uses your first balance and
  your bills."* It currently hides at the bottom of the forecast page as `.note`. Put it where
  the entering happens — that's the one place the owner can fix it.

### 3.3 Promote "what if" onto the forecast chart

The late-payment test is the most convincing thing in the app — move a payment, watch the
line bend, see the verdict flip. It is the **ninth** item in the sidebar, under "Extras".

The chart already supports an `alt` series (`app.js` `d.alt`, drawn as a dashed amber line)
and `/api/shops/<id>/extras/late-payment` already answers live. Put the control under the
chart on the forecast page itself: *"What if [the school canteen] pays [7] days late?"* → the
line bends, the verdict chip updates, no page reload. The plumbing exists; it is a template
and ~20 lines of the JS that `extra_late.html` already has.

### 3.4 "Paid" needs a date and an undo

The Paid button stamps *today*. A bill paid Friday and entered Monday is recorded 3 days late
— and lateness is exactly what the model learns from to place future bills. The most common
one-click action silently poisons the input.

Make it a two-field popover (date defaults to today, amount defaults to the full figure, so
partial payments work), and give the success message an **Undo**.

### 3.5 A week sheet worth printing

`@media print{.top,.side{display:none}}` exists but no screen is designed for paper. Shop
owners tape things to the wall. One A4: this week's verdict, the days with bills, who to
chase, the amount to keep aside. Reuses data already on the forecast and chase pages.

### 3.6 Totals and grouping in Bills

"Coming up" has no sum. The first question an owner has is *"how much is going out this
week?"* — add a sticky total row and group by week (`This week · Next week · Later`), with
late lines pinned to the top. Low effort, immediately useful, and it makes the table legible
at 30 rows instead of 4.

---

## 4. Suggested order

| Phase | Work | Why here |
|---|---|---|
| **1 · Honesty** | Self-host fonts + icons (1.1) · delete count-up (1.3) · RTL currency (1.3) | The app's two headline claims — offline and trustworthy numbers — are currently false. Half a day. |
| **2 · Reachable** | Bills as cards on mobile (1.2) · date-input fix · contrast · chart touch + keyboard (1.7) | Makes the app usable on the device it's used on. |
| **3 · Clear** | Rebuild `parts/answer.html` to verdict → action → figures (§2) · fix the Careful copy · collapse Proof/Extras in the nav | The screen everyone sees first. No backend change beyond the card builder. |
| **4 · Sticky** | Catch-up + repeat + completeness on Sales (3.2) · totals & grouping in Bills (3.6) · Paid date + undo (3.4) | The daily loop the model depends on. |
| **5 · Deeper** | Recurring bills (3.1) · what-if on the chart (3.3) · week sheet (3.5) | Real feature work; recurring bills touches the model and migrations. |
| **6 · Tidy** | One confirm component (1.5) · signup link (1.6) · a `DESIGN.md` capturing the tokens already in `app.css` | Keeps it from drifting again. |

Phases 1–3 are a day or two and would lift the app more than anything else on the list.

---

## 5. One thing I'd argue against

Don't add a dark mode, a dashboard with more KPI tiles, or chart libraries. The app's edge is
that it answers in one word and one sentence, in three languages, with no dependencies and no
internet. Every one of those would cost that edge. The work above is about removing noise
around the answer, not adding surfaces.
