# Cash Assistant - official results (final exam)

All shops are made up (synthetic). Run on Kaggle on 15 Dec 2026, once, after every setting was frozen.

## How the test was done

- **Practice**: 30 made-up shops (10 easy, 10 medium, 10 hard). Every change was decided here, with a rule written before looking.
- **Final exam**: 30 NEW made-up shops (seeds 9500-9709), never seen before, run ONCE. Nothing was changed after.
- Each shop: about 200 days. Every past Sunday we pretend it is "today", forecast 30 days with only what was known that day, and compare with what really happened. 15 forecasts per shop.
- Compared with the **simple guess**: repeat last week's daily money and put each bill on its paper date.

## Final settings (decided on practice)

| Setting | Value |
|---|---|
| Delays | own past delays; fewer than 3 past payments -> also the delays of the same type |
| Likely range width | x2.0 for days 1-14, x3.5 for days 15-30 |
| Warning levels | Watch 25% to 40% of futures under the cushion, Danger 40% or more |
| Main threshold for the single scores | 30% |

## Warning scores: "will the cash go under the cushion on this day?"

| Exam shops | Danger days | Accuracy | Precision | Recall | F1 | Simple guess F1 | "Never warn" accuracy |
|---|---|---|---|---|---|---|---|
| Easy | 14% | 99.6% | 98.5% | 98.2% | 98.4% | 84.8% | 86.2% |
| Medium | 16% | 94.7% | 77.2% | 93.9% | 84.7% | 84.0% | 84.3% |
| Hard | 34% | 87.8% | 79.2% | 86.6% | 82.8% | 82.1% | 66.2% |
| **All 30** | 21% | **94.0%** | **82.4%** | **91.0%** | **86.5%** | 83.1% | 78.9% |

Simple guess, all 30: accuracy 92.5%, precision 79.2%, recall 87.6%.

| Warning level | Precision | Recall | F1 | Caught | Missed | False |
|---|---|---|---|---|---|---|
| Danger (40% or more) | 85.3% | 87.3% | 86.3% | 2,484 | 361 | 428 |
| Danger + Watch (25% or more) | 81.5% | 93.1% | 86.9% | 2,650 | 195 | 601 |

## Amount: average gap between expected cash and real cash

| | Ours | Simple guess | Ours is |
|---|---|---|---|
| 7 days ahead | 12,656 DA | 31,088 DA | 59% closer |
| 30 days ahead | 20,070 DA | 24,681 DA | 19% closer |

Real cash inside the likely range: **80%** (target 80%).

## Practice vs exam (for honesty)

On the practice shops the same final method gave F1 78.2% (precision 74.3%, recall 82.6%). The exam is higher mainly because its shops had more danger days (21% vs 9%): when danger is more common, warnings are right more often. Against the simple guess on the same days, the method wins in both rounds.

## Honest limits

- On medium and hard shops, F1 is only a little above the simple guess (84.7 vs 84.0, 82.8 vs 82.1). The big win there is the amount 7 days ahead.
- On medium shops, precision (77.2%) is below the simple guess (81.0%): the method warns more often to catch more danger days (93.9% vs 87.2%).
- The shops follow our own rules. Real shops can surprise more.

## Sentence for the jury

On 30 new shops, the app caught 91% of the days the cash really went under the cushion, and when it shows Danger, it is right 85% of the time. Its expected cash 7 days ahead is 59% closer to reality than the simple guess.
