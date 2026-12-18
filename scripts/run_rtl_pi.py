"""Verify the training lock and run the v7 paired evaluation using the C4 bridge."""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_rtl_readout import contrast, require, run, verify
from scripts.tune_pi import DIGEST, PROTOCOL, control, train
from src.control.fixed_point import PIState

REPORT = ROOT / "reports/rtl_study_v7.json"


def check_duty(trace, registers, gains):
    pi = PIState()
    for row in trace:
        if row["sample_valid"] == "1":
            duty = control(
                pi,
                int(row["adc_code"]),
                registers,
                round(float(row["setpoint_c"]) * 64),
                gains["kp_q14"],
                gains["ki_per_sample_q14"],
            )
            require(
                (duty is None) == bool(int(row["fault_cause"]))
                and (duty or 0) == int(row["duty_q8"]),
                "PI duty mismatch",
            )


def summarize_pi(rows, candidate="tuned"):
    results = {}
    for mv in sorted({r["mv"] for r in rows}):
        arms = ("baseline", candidate)
        groups = {
            arm: [x for x in rows if x["mv"] == mv and x["arm"] == arm] for arm in arms
        }
        flags = {
            a: {x["case"]: x["passed"] for x in g if not x["matched"]}
            for a, g in groups.items()
        }
        stats = results[str(mv)] = contrast(flags[candidate], flags["baseline"])
        stats["delay"] = {}
        for arm, group in groups.items():
            stats[arm] = sum(flags[arm].values())
            short = {x["matched"]: x["passed"] for x in group if x["matched"]}
            stats["delay"][arm] = contrast(short, {k: flags[arm][k] for k in short})
        faults = {
            a: {r["case"] for r in group if r["faults"] and not r["matched"]}
            for a, group in groups.items()
        }
        stats["new_faults"] = sorted(faults[candidate] - faults["baseline"])
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ("run", "resume", "verify"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    os.chdir(ROOT)
    train(True)
    if args.verify:
        verify(REPORT, PROTOCOL, DIGEST, summarize_pi)
    else:
        run(args.resume, args.workers, REPORT, PROTOCOL, DIGEST, summarize_pi)
