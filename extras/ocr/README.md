# extras/ocr — read a photo of a bill (not built yet)

Goal: the owner takes a photo of a supplier bill; the app proposes a **planned bill** line.

Where to plug in:

1. `extras/ocr/read_bill.py` → `read_bill(image_bytes) -> {"what": str, "amount": float, "due": "YYYY-MM-DD"}`
   (any OCR engine; keep it running on the computer so the photo never leaves the shop).
2. Show the result to the owner **to check and correct** before saving.
3. Save with the existing function, nothing else to change:
   ```python
   from backend.actions import add_planned
   add_planned(shop, "bill", what, amount, due)
   ```
4. Optional API route in `backend/api.py`: `POST /api/shops/<id>/ocr` (multipart image) → the 3 fields.

Rule: OCR only fills the form. It never changes the model or writes a number the owner did not confirm.
