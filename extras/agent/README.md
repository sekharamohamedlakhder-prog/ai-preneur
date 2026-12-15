# extras/agent — an assistant that adds lines (not built yet)

Goal: the owner says or types "rent 40,000 on the 5th" or "Ali will pay me 15,000 next week";
the agent turns it into a line.

Where to plug in:

1. `extras/agent/parse.py` → `parse(text, today) -> {"kind": "bill"|"income"|"sales", "what", "amount", "due"}`.
2. Show the parsed line to the owner to confirm.
3. Save with the existing functions:
   ```python
   from backend.actions import add_planned, save_sales
   add_planned(shop, kind, what, amount, due)   # bills and money expected
   save_sales(shop, day, amount)                # sales of the day
   ```
4. The agent may *read* the answer (`backend.actions.forecast(shop, lang)` → `text`) to reply,
   but it never writes sentences about money itself: those come from `model/sentences.py`.

Rules: the model stays frozen; the agent only fills forms; nothing is paid or sent.
