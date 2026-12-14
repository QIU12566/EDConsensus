"""Verify regenerated results and package a clean git checkout for offline use."""

import csv
import hashlib
import math
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0"
PREFIX = f"EDConsensus-{VERSION}"
MODES = ("analytical", "reference", "physical")


def check_tables():
    for name in ("summary.csv", "study.csv"):
        def rows(folder):
            with (ROOT / folder / name).open(encoding="utf-8", newline="") as stream:
                return list(csv.reader(stream))

        expected, observed = rows("docs/benchmark"), rows("results")
        for line, (a, b) in enumerate(zip(expected, observed, strict=True), 1):
            for left, right in zip(a, b, strict=True):
                if left == right:
                    continue
                if not math.isclose(float(left), float(right), rel_tol=1e-8, abs_tol=1e-8):
                    raise ValueError(f"{name} line {line} differs: {left} vs {right}")


def main():
    check_tables()
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT
    ).decode("utf-8").split("\0")
    paths = {p for p in tracked if p}
    paths.update(("dist/edconsensus.pyz", f"dist/edconsensus-{VERSION}-py3-none-any.whl",
                  "results/index.html", "results/summary.json", "results/summary.csv",
                  "results/study.csv"))
    for mode in MODES:
        paths.add(f"results/{mode}/overview.png")
        for case, length in enumerate((300, 800, 300, 1000), 1):
            base = f"results/{mode}/case{case}"
            paths.update((base + ".csv", base + ".png"))
            with (ROOT / (base + ".csv")).open(encoding="utf-8", newline="") as stream:
                rows = list(csv.reader(stream))
                if len(rows) != length + 2 or any(len(row) != 63 for row in rows):
                    raise ValueError(f"Unexpected trajectory shape for {base}")
    archive = ROOT / f"{PREFIX}-offline.zip"
    checks = []
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as out:
        for name in sorted(paths):
            file = ROOT / name
            if file.is_symlink() or not file.is_file() or not file.stat().st_size:
                raise ValueError(f"Missing or unsafe input {name}")
            data = file.read_bytes()
            checks.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
            out.writestr(f"{PREFIX}/{name}", data)
        out.writestr(f"{PREFIX}/SHA256SUMS.txt", "".join(checks))
    with ZipFile(archive) as result:
        if result.testzip() is not None:
            raise ValueError("Invalid archive")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="ascii", newline="\n"
    )
    print(digest, archive.name)


if __name__ == "__main__":
    main()
