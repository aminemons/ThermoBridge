"""Run and replay the frozen v10 synchronous age study."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_rtl_predictor import check_feedback, instrument
from scripts.run_rtl_readout import require, run, verify

DIGEST = "aac78916384787896b9212df5bf78af9dbfe88e11bdcce9e5233c4aea6ffb468"
PROTOCOL = ROOT / "configs/rtl_study_v10.json"
REPORT = ROOT / "reports/rtl_study_v10.json"


def source():
    top = instrument((ROOT / "rtl/v10_feedback.svh").read_text())
    anchor = "    input  wire                  adc_valid,"
    require(top.count(anchor) == 1, "ADC port")
    return top.replace(anchor, anchor + "\n    input  wire [1:0]            adc_age,")


def variant(build):
    build.mkdir(parents=True, exist_ok=True)
    path = build / "thermobridge_v10.sv"
    path.write_text(source())
    return path


class AgeFilter:
    """Reference using consecutive observations and a three-sample lease."""

    def __init__(self):
        self.recent = []
        self.remaining = 0

    def sample(self, tag, valid=True):
        if not valid:
            self.recent.clear()
            self.remaining = 0
        elif tag:
            self.recent = (self.recent + [tag])[-3:]
            if self.recent == [tag] * 3:
                self.remaining = 3
                return tag, 1
            self.remaining = 0
        elif self.remaining:
            self.remaining -= 1
            return self.recent[-1], 2
        else:
            self.recent.clear()
        return 2, 0


def audit_age(trace, case, metrics, manifest, registers, gains):
    key = f"build/rtl-experiment/{metrics['run_id']}/thermobridge_v10.sv"
    require(
        manifest["input_sha256"][key] == hashlib.sha256(source().encode()).hexdigest(),
        "age top",
    )
    filt = AgeFilter()
    expected = []
    unavailable = range(*case["missing"]) if case["missing"] else ()
    ages = case["ages"]
    for i, row in enumerate(trace):
        if row["sample_valid"] != "1":
            filt.sample(0, False)
            continue
        tag = 0 if i in unavailable else case.get("wrong_tag") or ages[i % len(ages)]
        expected.append([tag, *filt.sample(tag, not int(row["fault_cause"]))])
    require(metrics["age_log"] == expected, "age or fallback mismatch")
    check_feedback(
        trace, registers, gains, [x[1] for x in expected], metrics["feedback_q6"]
    )


def summary(rows):
    p = json.loads(PROTOCOL.read_text())
    base = {(r["case"], r["mv"]): r["passed"] for r in rows if r["arm"] == "predictor"}
    adaptive = [r for r in rows if r["arm"] == "adaptive"]

    def counts(group):
        pairs = [(base[r["case"], r["mv"]], r["passed"]) for r in group]
        return {
            "n": len(pairs),
            "fixed": sum(a for a, b in pairs),
            "adaptive": sum(b for a, b in pairs),
            "recovered": sum(b and not a for a, b in pairs),
            "lost": sum(a and not b for a, b in pairs),
        }

    primary = [r for r in adaptive if r["mv"] in p["primary_mv"]]
    stats = counts(primary)
    nominal = counts(
        [
            r
            for r in adaptive
            if r["mv"] == 180
            and r["profile"] == "E01_nominal"
            and r["timing"] in ("one", "two", "three")
        ]
    )
    faults = sum(r["faults"] for r in rows)
    return {
        "primary": stats,
        "nominal": nominal,
        "powered_faults": faults,
        "matrix_pass": stats["adaptive"] * 100 >= p["minimum_percent"] * stats["n"]
        and not nominal["lost"]
        and not faults,
        "timing": {
            t: counts([r for r in primary if r["timing"] == t])
            for t in sorted({r["timing"] for r in primary})
        },
        "supplies": {
            str(v): counts([r for r in adaptive if r["mv"] == v])
            for v in sorted({r["mv"] for r in adaptive})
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
