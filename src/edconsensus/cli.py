"""Export trajectories, stage summaries and optional Matplotlib figures."""

import argparse
import csv
import json
import sys
from pathlib import Path

from . import __version__, run_case, summaries
from .model import MODES, WINDOWS


def export_trace(path, rows):
    size = len(rows[0].prices)
    fields = ["k", "time_s", "generation_mw", "demand_mw", "mismatch_mw"]
    fields += [f"{key}_{n}" for key in ("lambda", "p") for n in range(1, size + 1)]
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        for r in rows:
            writer.writerow([r.k, r.time_s, r.generation_mw, r.demand_mw,
                             r.mismatch_mw, *r.prices, *r.powers])


def write_table(path, records):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main(argv=None):
    p = argparse.ArgumentParser(prog="edconsensus", description="Consensus dispatch experiments")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--mode", choices=(*MODES, "all"), default="analytical")
    p.add_argument("--case", choices=tuple(WINDOWS), type=int, help="omit for all four cases")
    p.add_argument("--steps", type=int, help="override simulation horizon")
    p.add_argument("--epsilon", type=float, default=0.005, help="leader feedback gain")
    p.add_argument("--out", type=Path, help="new output directory")
    p.add_argument("--plots", action="store_true", help="draw all cases with Matplotlib")
    p.add_argument("--study", action="store_true",
                   help="also run fixed 300-step gain tests and 5000-step sparse case")
    args = p.parse_args(argv)
    if args.plots and (not args.out or args.case or args.steps):
        p.error("--plots requires --out and the four default horizons")
    if args.study and not args.out:
        p.error("--study requires --out")
    try:
        if args.plots:
            from .plot import plot_suite
        if args.out and args.out.exists():
            raise ValueError("Select a new --out directory to preserve existing results")
        modes = MODES if args.mode == "all" else (args.mode,)
        cases = WINDOWS if args.case is None else (args.case,)
        records = []
        experiments = []
        for mode in modes:
            traces = {n: run_case(n, mode, steps=args.steps, epsilon=args.epsilon) for n in cases}
            if args.out:
                folder = args.out / mode
                folder.mkdir(parents=True, exist_ok=False)
            for n, trace in traces.items():
                if args.out:
                    export_trace(folder / f"case{n}.csv", trace)
                for row in summaries(trace):
                    records.append({"mode": mode, "case": n, "epsilon": args.epsilon, **row})
                    settled = row["settled_from_step"]
                    print(f"{mode:10} S{n} k={row['first_step']:4}-{row['last_step']:4} "
                          f"central={row['central_price']:.8f} "
                          f"mean={row['mean_price']:.8f} gap={row['mismatch_mw']:+.6g} MW "
                          f"settled_from={settled if settled is not None else 'not_met'}")
            if args.plots:
                plot_suite(traces, folder)
            if args.study:
                for n, gain, length in [(1, 0.00001, 300), (1, 0.005, 300),
                                        (1, 0.02, 300), (2, 0.005, 5000)]:
                    result = run_case(n, mode, steps=length, epsilon=gain)
                    experiments.append({"mode": mode, "case": n, "epsilon": gain,
                                        **next(summaries(result))})
        if args.out:
            write_table(args.out / "summary.csv", records)
            if experiments:
                write_table(args.out / "study.csv", experiments)
            metadata = {"version": __version__, "time_step_s": 0.02, "leaders": [1, 11],
                        "balance_tol_mw": 0.01, "price_tol": 0.001, "tail_samples": 10,
                        "segments": records, "supplementary_runs": experiments}
            (args.out / "summary.json").write_text(json.dumps(metadata, indent=2, allow_nan=False)
                                                    + "\n", encoding="utf-8")
    except (OSError, ValueError, ArithmeticError, ImportError) as exc:
        print(f"edconsensus: {exc}", file=sys.stderr)
        return 2
    return 0
