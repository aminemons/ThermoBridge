"""Exhaustive, training-only v7 PI search using the RTL integer reference."""

import argparse
import json
import math
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_manifest import sha256_file
from scripts.run_rtl_readout import BASE, model_configs
from src.control.fixed_point import PIState, calibrate, feedforward_q8
from src.physics.rc import ThermalRC
from src.sensing.ranging import configured, startup
from src.sensing.readout import HeaterReadout

PROTOCOL = ROOT / "configs/rtl_study_v7.json"
DIGEST = "ddbc4d643151bdfca59ba53093c0f7a560b3ab5a57c7c2951e1fe2ac4e76da3a"
LOCK = ROOT / "configs/rtl_pi_v7.json"
GRID = ROOT / "reports/rtl_pi_v7_training.json"


def control(pi, code, registers, target, kp, ki):
    temp = calibrate(code, *registers)
    if code in (0, 4095) or temp >= 110 * 64:
        return None
    return pi.update(
        temp_q6=temp,
        setpoint_q6=target,
        kp_q14=kp,
        ki_q14=ki,
        ff_q8=feedforward_q8(target),
    )


def simulate(case, device, choice, supply, kp, ki):
    plant = ThermalRC(
        r_th_k_per_w=BASE["r_th_k_per_w"] * case["rth_scale"],
        c_th_j_per_k=BASE["c_th_j_per_k"] * case["cth_scale"],
        ambient_c=case["ambient_c"],
        heater_v=supply,
        heater_r_ohm=device.r0_ohm,
        r_tcr_per_k=device.tcr_per_k,
    )
    sensor = HeaterReadout(configured(device, choice["setting"]), case["seed"])
    temp = plant.ambient_c
    for _ in range(device.delay_samples + 1):
        sample = sensor.sample(temp, 1 / 256)
    pi = PIState()
    errors = []
    fault = False
    for i in range(159):
        target = case["initial_setpoint_c"] + (case["step_c"] if i >= 132 else 0)
        if i >= 106:
            errors.append(temp - target)
        duty = (
            None
            if fault
            else control(pi, sample.code, choice["registers"], target * 64, kp, ki)
        )
        fault = duty is None
        applied = 0 if fault else max(1, duty) / 256
        temp = plant.step(temp, applied, 0.001)
        sample = sensor.sample(temp, applied)
    rmse = math.sqrt(sum(x * x for x in errors) / len(errors))
    peak = max(0, max(errors))
    settled = any(
        max(map(abs, errors[i : i + 10])) <= 2 for i in range(26, len(errors) - 9)
    )
    return [case["id"], supply, rmse, peak, fault, settled]


def tune(p):
    fixtures = []
    for case in p["training"]:
        device, nominal = model_configs(case)
        choice = startup(device, nominal, case, p["arms"]["tuned"], p["policy"])[
            "decision"
        ]
        if choice["status"] != "ready":
            raise ValueError(f"development startup rejected: {case['id']}")
        fixtures.extend((case, device, choice, v) for v in p["heater_supplies_v"])
    scores = []
    for kp, ki in product(p["grid"]["kp"], p["grid"]["ki"]):
        rows = [simulate(*x, kp, ki) for x in fixtures]
        rank = [
            sum(x[4] for x in rows),
            sum(
                bool(f or not settled or r > 2 or peak > 5)
                for _, _, r, peak, f, settled in rows
            ),
            max(max(x[2] / 2, x[3] / 5) for x in rows),
            sum(x[2] for x in rows) / len(rows),
            kp,
            ki,
        ]
        scores.append({"kp": kp, "ki": ki, "rank": rank, "metrics": rows})
    scores.sort(key=lambda x: x["rank"])
    best = scores[0]
    return {
        "winner": dict(
            p["fixed_controller"], kp_q14=best["kp"], ki_per_sample_q14=best["ki"]
        ),
        "columns": ["case", "supply_v", "rmse_c", "overshoot_c", "fault", "settled"],
        "scores": scores,
    }


def controller(p, arm):
    if (
        sha256_file(LOCK)
        != "235e02a76bc9744a4f723aafa5df8971fcd57dca0cbb0e1dd1db63e7199b50d8"
    ):
        raise ValueError("modified v7 selection")
    return (
        json.loads(LOCK.read_text())["controller"]
        if arm == "tuned"
        else p["fixed_controller"]
    )


def train(check):
    if sha256_file(PROTOCOL) != DIGEST:
        raise ValueError("modified v7 protocol")
    result = tune(json.loads(PROTOCOL.read_text()))
    blob = json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"
    if check:
        if GRID.read_text() != blob:
            raise ValueError("training replay mismatch")
    else:
        GRID.write_text(blob)
    lock = {
        "protocol_sha256": DIGEST,
        "grid_sha256": sha256_file(GRID),
        "controller": result["winner"],
    }
    if check:
        if json.loads(LOCK.read_text()) != lock:
            raise ValueError("selection mismatch")
    else:
        LOCK.write_text(json.dumps(lock, indent=2) + "\n")
    print("Development winner", result["scores"][0]["rank"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    train(parser.parse_args().check)
