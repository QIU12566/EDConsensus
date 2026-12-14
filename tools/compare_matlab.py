"""Compare independent MATLAB and Python CSV exports, including transient states."""

import argparse
import csv
import math
from pathlib import Path


def verify(python_root, matlab_root):
    for mode in ("analytical", "reference", "physical"):
        for case, steps in enumerate((300, 800, 300, 1000), 1):
            rel = Path(mode) / f"case{case}.csv"
            peak = 0.0
            with (python_root / rel).open(encoding="utf-8-sig", newline="") as f1, (
                matlab_root / rel
            ).open(encoding="utf-8-sig", newline="") as f2:
                a, b = csv.reader(f1), csv.reader(f2)
                header = next(a)
                if len(header) != 63 or next(b) != header:
                    raise ValueError(f"{rel} header mismatch")
                count = 0
                for k, (x, y) in enumerate(zip(a, b, strict=True)):
                    if len(x) != 63 or len(y) != 63 or float(x[0]) != k or float(y[0]) != k:
                        raise ValueError(f"{rel} invalid shape or index at step {k}")
                    for key, v, w in zip(header, map(float, x), map(float, y)):
                        delta = abs(v - w)
                        if not math.isfinite(delta) or delta > 1e-8:
                            raise ValueError(f"{rel} k={k} {key} differs: {v} vs {w}")
                        peak = max(peak, delta)
                        count += 1
                if count != 63 * (steps + 1):
                    raise ValueError(f"{rel} wrong row count")
            print(f"{rel.as_posix()} values={count} max_abs={peak:.12g}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("python_root", type=Path)
    parser.add_argument("matlab_root", type=Path)
    args = parser.parse_args()
    verify(args.python_root, args.matlab_root)
