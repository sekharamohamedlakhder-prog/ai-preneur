"""The bill reader (frontend/static/js/scan.js) pulls the amount, the date and the name
out of the text that OCR reads off a photo. It is the part most likely to go wrong
quietly, so its rules are checked here against sample bills.

The reader is JavaScript because it runs in the browser, so these cases are run with
node. Where node is not installed the test says so and is skipped.
"""
import json
import shutil
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

BASE = Path(__file__).resolve().parent.parent
SCAN_JS = BASE / "frontend" / "static" / "js" / "scan.js"
CASES = Path(__file__).resolve().parent / "scan_cases.json"
KNOWN = ["Wholesaler Ahmed", "Shop rent", "Electricity (Sonelgaz)", "شراء كبير"]

RUNNER = """
const fs = require('fs');
global.document = {querySelector: () => null, getElementById: () => null};
global.window = {};
eval(fs.readFileSync(process.argv[2], 'utf8'));
const cases = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const known = JSON.parse(process.argv[4]);
console.log(JSON.stringify(cases.map(c => {
  const g = window.readBill(c.text, known);
  return {label: c.label, want: c.want,
          got: {amount: g.amount, due: g.due, name: g.name, readable: g.readable}};
})));
"""


class BillReader(SimpleTestCase):
    def test_sample_bills_are_read_correctly(self):
        node = shutil.which("node") or shutil.which("nodejs")
        if not node:
            self.skipTest("node is not installed: the bill reader's rules were not checked")
        runner = BASE / "tests" / "_run_scan.js"
        runner.write_text(RUNNER, encoding="utf-8")
        try:
            out = subprocess.run([node, str(runner), str(SCAN_JS), str(CASES), json.dumps(KNOWN)],
                                 capture_output=True, text=True, timeout=60)
        finally:
            runner.unlink(missing_ok=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        for row in json.loads(out.stdout):
            for field, expected in row["want"].items():
                self.assertEqual(row["got"][field], expected,
                                 "%s -> %s: got %r, expected %r"
                                 % (row["label"], field, row["got"][field], expected))
