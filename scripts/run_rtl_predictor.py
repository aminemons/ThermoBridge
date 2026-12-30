"""Generate the experimental top, replay RTL feedback and run the v8 matrix."""

import argparse
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_manifest import sha256_file
from scripts.run_rtl_pi import summarize_pi
from scripts.run_rtl_readout import require, run, verify
from src.control.fixed_point import PIState, calibrate, feedforward_q8
from src.control.predictor import Predictor

PROTOCOL = ROOT / "configs/rtl_study_v8.json"
REPORT = ROOT / "reports/rtl_study_v8.json"
DIGEST = "48d7570af3b498f8d5f3c1f87a72698656ba40b6bc3176f6ef6642179b30f8b3"


def variant_source(delay):
    require(delay in (1, 2, 3), "unsupported sample delay")
    return instrument(
        (ROOT / "rtl/v8_feedback.svh").read_text().replace("V8_DELAY", str(delay))
    )


def instrument(hook):
    original = ROOT / "rtl/thermobridge_top.sv"
    require(
        sha256_file(original)
        == "2c6e11c35ea9bbc133da332f997097d656f8bee050e0257a6144ca4d522589e8",
        "unexpected release RTL",
    )
    source = original.read_text()
    anchor = "    wire signed [16:0] error_wide"
    operand = "$signed({calibrated_temp[15], calibrated_temp})"
    require(source.count(anchor) == source.count(operand) == 1, "PI insertion point")
    return source.replace(anchor, hook + anchor).replace(
        operand, "$signed({feedback_q6[15], feedback_q6})"
    )


def verify_top(expected, delay):
    require(
        hashlib.sha256(variant_source(delay).encode()).hexdigest() == expected,
        "experimental top digest",
    )


def variant(build, delay):
    build.mkdir(parents=True, exist_ok=True)
    top = build / "thermobridge_v8.sv"
    top.write_text(variant_source(delay))
    return top


def check_feedback(trace, registers, gains, delay, observations, *, model=None):
    dynamic = isinstance(delay, list)
    if model is None:
        model = Predictor(2 if dynamic else delay)
    pi = PIState()
    n = 0
    for row in trace:
        if row["sample_valid"] != "1":
            model.sample(0, 0, False)
            continue
        code = int(row["adc_code"])
        raw = calibrate(code, *registers)
        trip = code in (0, 4095) or raw >= 110 * 64
        if dynamic:
            model.delay = delay[n]
        predicted = model.sample(raw, pi.duty_q8, not trip)
        require(
            n < len(observations) and observations[n] == predicted, "feedback mismatch"
        )
        n += 1
        require(bool(int(row["fault_cause"])) == trip, "raw protection mismatch")
        if code not in (0, 4095):
            require(
                float(row["estimated_temp_c"]) * 64 == raw, "raw telemetry mismatch"
            )
        target = round(float(row["setpoint_c"]) * 64)
        duty = (
            0
            if trip
            else pi.update(
                temp_q6=predicted,
                setpoint_q6=target,
                kp_q14=gains["kp_q14"],
                ki_q14=gains["ki_per_sample_q14"],
                ff_q8=feedforward_q8(target),
            )
        )
        require(duty == int(row["duty_q8"]), "predictor duty mismatch")
    require(n == len(observations), "feedback count")


def summary(rows):
    return summarize_pi(rows, "predictor")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ("run", "resume", "verify"):
        mode.add_argument("--" + name, action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    mode.add_argument("--emit-top", type=Path)
    parser.add_argument("--delay", choices=(1, 2, 3), type=int, default=3)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.emit_top:
        print(variant(args.emit_top, args.delay))
    elif args.verify:
        verify(REPORT, PROTOCOL, DIGEST, summary)
    else:
        run(args.resume, args.workers, REPORT, PROTOCOL, DIGEST, summary)
