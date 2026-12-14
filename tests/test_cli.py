import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from edconsensus.cli import main


class CommandTests(unittest.TestCase):
    def test_export_and_protect_existing_results(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "out"
            args = ["--case", "4", "--out", str(dest)]
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(args), 0)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 2)
            doc = json.loads((dest / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual([r["active"] for r in doc["segments"]], [29, 28, 29])
            with (dest / "analytical" / "case4.csv").open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual((len(rows), len(rows[0])), (1001, 63))
            self.assertEqual(float(rows[600]["p_29"]), 67.92)

    def test_invalid_epsilon(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--epsilon", "nan"]), 2)
