"""Frozen v9 timing uncertainty study. Reuse the v6 archive and v8 RTL audits."""

import argparse
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_rtl_readout import BASE, require, run, verify
from src.physics.rc import ThermalRC

DIGEST = "cb7eb1b7777008f2eb7c1bcb4a2021efe382ca90f3c76d8a82f357dcf6e3f9dd"
PROTOCOL = ROOT / "configs/rtl_study_v9.json"
REPORT = ROOT / "reports/rtl_study_v9.json"


def ideal_rmse(case, mv):
    """Optimistic reference with perfect pre-step tracking and no anticipation."""
    plant = ThermalRC(
        BASE["r_th_k_per_w"] * case["rth_scale"],
        BASE["c_th_j_per_k"] * case["cth_scale"],
        case["ambient_c"],
        mv / 1000,
        BASE["heater_r_ohm"] * case["heater_r_scale"],
        BASE["r_tcr_per_k"] * case["tcr_scale"],
    )
    temp = case["initial_setpoint_c"]
    target = temp + case["step_c"]
    squared = 0
    for _ in range(27):
        squared += (target - temp) ** 2
        temp = min(target, plant.step(temp, 1, 0.001))
    return math.sqrt(squared / 53)


def diagnostics(case, mv, trace, metrics):
    feedback = metrics.get("feedback_q6", [])
    raw = [
        round(float(r["estimated_temp_c"]) * 64)
        for r in trace
        if r["sample_valid"] == "1"
    ]
    corrections = [abs(a - b) for a, b in zip(feedback, raw)] if feedback else []
    require(max(corrections, default=0) <= 384, "predictor correction exceeded 6 C")
    return {
        "timing": case["timing"],
        "programmed": case["programmed"],
        "age_pattern": " ".join(map(str, case["ages"])),
        "at_limit": corrections.count(384),
        "ideal_rmse": ideal_rmse(case, mv),
        "full_post": sum(
            r["post_step"] == "1" and r["duty_q8"] == "256" for r in trace
        ),
    }


def summary(rows):
    p = json.loads(PROTOCOL.read_text())
    base = {(r["case"], r["mv"]): r["passed"] for r in rows if r["arm"] == "baseline"}
    pred = [r for r in rows if r["arm"] == "predictor"]

    def counts(group):
        pairs = [(base[r["case"], r["mv"]], r["passed"]) for r in group]
        return {
            "n": len(pairs),
            "baseline": sum(a for a, b in pairs),
            "predictor": sum(b for a, b in pairs),
            "recovered": sum(b and not a for a, b in pairs),
            "lost": sum(a and not b for a, b in pairs),
        }

    primary = counts([r for r in pred if r["mv"] in p["primary_mv"]])
    nominal = counts(
        [
            r
            for r in pred
            if r["mv"] == 180
            and r["profile"] == "E01_nominal"
            and r["timing"].startswith("matched")
        ]
    )
    faults = sum(r["faults"] for r in rows)
    passed = (
        primary["predictor"] * 100 >= p["minimum_percent"] * primary["n"]
        and nominal["lost"] == 0
        and faults == 0
    )
    return {
        "primary": primary,
        "nominal": nominal,
        "powered_faults": faults,
        "matrix_pass": passed,
        "supplies": {
            str(mv): counts([r for r in pred if r["mv"] == mv])
            for mv in sorted({r["mv"] for r in pred})
        },
    }


if __name__ == "__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ("run", "resume", "verify"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    if args.verify:
        verify(REPORT, PROTOCOL, DIGEST, summary)
    else:
        run(args.resume, args.workers, REPORT, PROTOCOL, DIGEST, summary)
    print(json.loads(REPORT.read_text())["summary"])
