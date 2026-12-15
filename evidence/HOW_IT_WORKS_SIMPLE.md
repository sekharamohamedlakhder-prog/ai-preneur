# How the Cash Assistant works - in simple words

Everything below uses the example shop **Green Store** (made up), from the file `green_store_simple.csv`. You can check every number in the test page.

---

## Part 1 - The words

| Word | What it means | Green Store example |
|---|---|---|
| **Cash** | All the money the shop has right now: the drawer + the bank account | 75,000 DA tonight (13 Dec) |
| **Safety cushion** | The minimum cash the owner wants to keep, always, for surprises (a broken fridge, a supplier who wants cash). The owner chooses it. Going under it is not bankruptcy, it is "danger zone". | 50,000 DA |
| **Normal day** | A day with only sales and small spending, no big bill | +5,000 DA (12,000 sales - 7,000 spending); Friday +3,000 DA |
| **Planned payment** | A big payment we know in advance: a bill to pay or money a customer owes | Rent 90,000 DA due 1 Jan |
| **Due date** | The day it should be paid | School canteen: 28 Dec |
| **Usual delay** | How many days late this same name paid before | School canteen paid 5, 6 and 6 days late |
| **Expected cash** | Our best guess of the cash at the end of a day | 31,000 DA on 1 Jan |
| **Bad case / good case** | A low guess and a high guess. Between them = the **likely range**: 8 times out of 10 the real cash lands inside | |
| **Chance below cushion** | Out of 1,000 possible futures, the share where the cash is under the cushion that day | 100% on 1 Jan |
| **Day at risk** | Expected cash under the cushion, or chance below cushion of 25% or more. **Watch** = chance 25% to 40% (orange), **Danger** = 40% or more, or expected cash under the cushion (red) | 1 Jan, 2 Jan |
| **Money missing** | Cushion minus the lowest expected cash = how much more money is needed to stay safe | 50,000 - 31,000 = 19,000 DA |

---

## Part 2 - The calculation, step by step

### Step 1 - Cash tonight
Add everything that already happened: cash at the start + all money in - all money out.
Green Store: 105,000 at the start (27 Sep), then 11 weeks of sales, spending, bills and customer payments = **75,000 DA tonight**.

### Step 2 - What a normal day brings
Take the last 28 days. For each day of the week, average (sales - small spending).
Green Store: Saturday to Thursday **+5,000 DA**, Friday **+3,000 DA**.
Days around payday (26th to 3rd) can be different: we measure that extra on the last 56 days (Green Store: 0, no payday effect).

### Step 3 - Put each planned payment on its most likely day
Most likely day = due date + usual delay of that same name.

| Payment | Due | Usually | Expected on |
|---|---|---|---|
| Electricity -8,000 | 20 Dec | only 1 past payment -> borrows the delays of the other bills: 2 days late | 22 Dec |
| Wholesaler Ahmed -25,000 | every Sunday | 2 days late | the Tuesday after |
| Helper salary -15,000 | 31 Dec | on time (3 past payments) | 31 Dec |
| Shop rent -60,000 | 1 Jan | on time (3 past payments) | 1 Jan |
| School canteen +30,000 | 28 Dec | 6 days late | 3 Jan |

Rule: a name with fewer than 3 past payments also uses the delays of all payments of the same type (bills with bills, customers with customers). With 1 or 2 payments, one lucky on-time payment would make us believe "always on time".

### Step 4 - Add day by day
Cash tomorrow = cash today + normal day + planned payments of that day.
Green Store: 30 Dec ends at 98,000 DA. 31 Dec: 98,000 + 5,000 - 15,000 (salary) = 88,000 DA. Fri 1 Jan: 88,000 + 3,000 - 60,000 (rent) = **31,000 DA**. The school canteen money arrives only on 3 Jan, two days too late.

### Step 5 - 1,000 possible futures (why we don't trust one line)
The future is not sure: the school canteen may pay 5 or 6 days late, a normal day may be better or worse. So we replay the next 30 days 1,000 times:
- each planned payment gets one of its real past delays, picked at random (or "never paid" if this customer left an invoice unpaid for more than 45 days before)
- each normal day gets one of the real past surprises (how much a past day was above or below normal), taken 7 days in a row so a bad week stays a bad week, and made bigger so the range is honest: x2.0 for days 1 to 14 (near days are easier to guess) and x3.5 for days 15 to 30 (numbers chosen on 30 practice shops: with them, 8 real days out of 10 land inside the range)

For each day we sort the 1,000 cash values:
- the middle one (500th) = **expected cash**
- the 100th = **bad case**, the 900th = **good case**
- how many are under the cushion / 1,000 = **chance below cushion**

### Step 6 - The answer for the owner
- **Danger** if the expected cash goes under the cushion, or the chance is 40% or more on some day
- **Be careful** if not, but the bad case or the chance (25% or more) says it could
- **Safe** otherwise

Green Store: **Danger - on Fri 1 Jan your cash may drop to 31,000 DA, 19,000 DA under your cushion, because of the rent (60,000 DA).**

### Step 7 - The "what if"
Move one payment to another day and redo steps 4 to 6.
- School canteen pays on time (28 Dec): lowest cash **56,000 DA**, no day under the cushion -> advice: "ask the school canteen to pay before 1 Jan"
- School canteen never pays: lowest cash **26,000 DA** on 5 Jan, 11 days under the cushion

No AI writes these sentences. They are fixed sentences, filled with the numbers from these steps.

---

## Part 3 - How we prove it works (the scores)

We take a shop's past, pretend "today" was a past Sunday, give the method only what was known that day, and compare its forecast with what really happened. We repeat this every Sunday: 15 forecasts per shop, 30 days each.

We did it in two rounds, on made-up shops:
1. **Practice**: 30 shops (easy, medium, hard) to find what to improve. All changes were decided here.
2. **Final exam**: 30 NEW shops the method never saw, run ONCE, after everything was frozen. These are the official numbers.

For each day there are 4 possible results:

| | The day was really in danger | The day was really calm |
|---|---|---|
| **We warned** | caught (good) | false warning (bad) |
| **We did not warn** | missed (very bad) | calm and right (good) |

Example with the Danger level on the final exam: caught **2,484**, missed **361**, false warnings **428**. So precision = 2,484 / (2,484 + 428) = **85.3%** and recall = 2,484 / (2,484 + 361) = **87.3%**.

| Score | Question it answers | Formula | Final exam (main threshold 30%) |
|---|---|---|---|
| **Accuracy** | How often were we right? | (caught + calm right) / all days | 94.0% |
| **Precision** | When we warn, how often is it real? | caught / (caught + false) | 82.4% |
| **Recall** | Of the real danger days, how many did we catch? | caught / (caught + missed) | 91.0% |
| **F1** | One number that balances precision and recall | 2 x precision x recall / (precision + recall) | 86.5% |

(The simple guess "like last week, bills on their date" on the same days: accuracy 92.5%, precision 79.2%, recall 87.6%, F1 83.1%.)

| Warning level | Precision | Recall |
|---|---|---|
| Danger (40% or more) | 85.3% | 87.3% |
| Danger + Watch (25% or more) | 81.5% | 93.1% |

**Why accuracy alone lies:** on the exam, 21% of the days were in danger. An app that NEVER warns is right on 78.9% of days, and is useless. That is why we look at precision, recall and F1.

**Why the exam F1 is higher than practice (86.5% vs 78.2%):** the exam shops had more danger days (21% vs 9%). When danger is more common, warnings are right more often. The fair test is against the simple guess on the same days: we win on every score.

**Why recall matters most for a shop:** a missed danger day = a bounced cheque or a supplier not paid. A false warning = the owner calls a customer for nothing.

**The gap in DA (final exam):** our expected cash is on average 12,656 DA from the real cash 7 days ahead (simple guess: 31,088, ours 59% closer) and 20,070 DA 30 days ahead (simple guess: 24,681, ours 19% closer). The real cash lands inside the likely range 80% of the time.

**Honest limits:** on medium and hard shops our F1 is only a little above the simple guess (84.7 vs 84.0, 82.8 vs 82.1); the big win there is the amount 7 days ahead. These shops are made by our own rules; real shops can surprise more.

**The sentence for the jury:** on 30 new shops, the app caught 91% of the days the cash really went under the cushion, and when it shows Danger, it is right 85% of the time.
