"""Paired v11 and fixed two-sample fallback, including coherent stamp errors."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_v11
from scripts.run_rtl_readout import require, run, verify

DIGEST = "2151901c2280296aa50157575aed3464e043ef9ad6a69b798acbd373f64ebce3"
PROTOCOL = ROOT / "configs/rtl_study_v12.json"
REPORT = ROOT / "reports/rtl_study_v12.json"


def predictor_source():
    """Keep the archived v11 module intact. Only mode zero changes."""
    source = (ROOT / "rtl/time_predictor.sv").read_text()
    anchor = "selected == 0 ? blend"
    require(source.count(anchor) == 1, "blind fallback anchor")
    return source.replace(anchor, "selected == 0 ? d2").replace(
        "blind blend", "fixed two"
    )


def predictor(build):
    build.mkdir(parents=True, exist_ok=True)
    path = build / "fixed_predictor.sv"
    path.write_text(predictor_source())
    return path


def verify_controls(row, trace, controls):
    timing = row["timing"]
    # With fixed fallback, a blind delay of two has the same feedback
    # as a timestamp reporting two, even when the actual delay is three.
    if row["arm"] == "fixed":
        timing = {"blind2": "two", "blind3": "false_three"}.get(timing, timing)
    if timing in ("shift", "blind1", "blind2", "blind3"):
        return
    timing = {"no_tag": "three", "wrong_tag": "two", "bad_stamp": "three"}.get(
        timing, timing
    )
    key = row["profile"], row["mv"], timing
    checksum = hashlib.sha256(trace).digest()
    require(
        controls.setdefault(key, checksum) == checksum, "paired timing control mismatch"
    )


def summary(rows):
    return run_v11.summary(rows, PROTOCOL, "timestamp", "fixed", "v11")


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
        run_v11.verify_repeat(
            REPORT,
            PROTOCOL,
            revision="019e839c73e8511c5978fa9c3177d8fef73225e8",
            digest="644f1f4a3332491e68e965a2370596305c1ed0b9e426a537718d6b3ae6095c11",
        )
    else:
        run(args.resume, args.workers, REPORT, PROTOCOL, DIGEST, summary)
    print(json.loads(REPORT.read_text())["summary"])
