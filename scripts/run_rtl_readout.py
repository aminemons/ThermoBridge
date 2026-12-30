"""Run, resume or independently replay the frozen v6 evidence bundle."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import mean
from tempfile import mkdtemp
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_manifest import sha256_file
from scripts.run_rtl_robustness import gates, require, verify_trace
from scripts.run_rtl_study import run_trial
from src.physics.rc import ThermalRC
from src.sensing.ranging import configured, startup
from src.sensing.readout import HeaterReadout, ReadoutConfig

PROTOCOL = ROOT / "configs/rtl_study_v6.json"
DIGEST = "db4db7bc176e854d91d9723e61f5a2c14551986453c6c48dff01edf34d6a9e89"
REPORT = ROOT / "reports/rtl_study_v6.json"
FILES = (
    "metrics.json",
    "trace.csv",
    "startup.json",
    "manifest.json",
    "run.log",
    "simulation.log",
)
BASE = json.loads((ROOT / "configs/evaluation_v1.json").read_text())["baseline"]


def slots(protocol):
    return [
        (c["id"], round(v * 1000), a)
        for c in protocol["evaluation"]
        for v in protocol["heater_supplies_v"]
        for a in protocol["arms"]
    ]


def check_keys(keys, protocol):
    require(sorted(keys) == sorted(slots(protocol)), "incomplete or duplicate slots")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def model_configs(case):
    nominal = ReadoutConfig(
        r0_ohm=BASE["heater_r_ohm"],
        divider_reference_ohm=BASE["heater_r_ohm"],
        excitation_v=0.018,
        tcr_per_k=BASE["r_tcr_per_k"],
        delay_samples=0,
    )
    device = replace(
        nominal,
        r0_ohm=nominal.r0_ohm * case["heater_r_scale"],
        tcr_per_k=nominal.tcr_per_k * case["tcr_scale"],
        delay_samples=case["delay_samples"],
        gain_error_fraction=case["gain_error"],
        offset_error_v=case["offset_v"],
        noise_rms_v=case["noise_rms_v"],
    )
    return device, nominal


def replay_cycle(trace, case, mv, device, setting):
    plant = ThermalRC(
        r_th_k_per_w=BASE["r_th_k_per_w"] * case["rth_scale"],
        c_th_j_per_k=BASE["c_th_j_per_k"] * case["cth_scale"],
        ambient_c=case["ambient_c"],
        heater_v=mv / 1000,
        heater_r_ohm=device.r0_ohm,
        r_tcr_per_k=device.tcr_per_k,
    )
    config = configured(device, setting)
    if "ages" in case:
        config = replace(config, delay_samples=0)
    sensor = HeaterReadout(config, case["seed"])
    conversions = []
    temp = plant.ambient_c
    for _ in range(device.delay_samples + 1):
        conversions.append(sensor.sample(temp, 1 / 256))
    latched = False
    ages = case.get("ages", [0])
    for i, row in enumerate(trace):
        observation = conversions[-1 - ages[i % len(ages)]]
        enabled = row["phase"] != "cooldown" and not latched
        if enabled:
            require(
                observation.valid
                and row["sample_valid"] == "1"
                and row["adc_code"] == str(observation.code),
                "ADC replay",
            )
        else:
            require(row["sample_valid"] == "0" and not row["adc_code"], "inactive ADC")
        latched |= bool(int(row["fault_cause"]))
        duty = int(row["duty_q8"])
        applied = max(duty, 1) / 256 if enabled and not latched else 0
        require(
            0 <= duty <= 256
            and float(row["applied_duty_including_measurement_pulse"]) == applied
            and math.isclose(float(row["temp_c"]), temp, rel_tol=1e-11)
            and math.isclose(
                float(row["heater_power_w"]), plant.power(applied, temp), rel_tol=1e-11
            ),
            "plant replay",
        )
        temp = plant.step(temp, applied, 0.001)
        conversions.append(sensor.sample(temp, applied))
        power = (
            device.excitation_v**2
            / (device.divider_reference_ohm + sensor.resistance(temp))
            if applied
            else 0
        )
        require(
            math.isclose(float(row["sensing_power_w"]), power, rel_tol=1e-11),
            "divider power",
        )


def gains(p, arm):
    if p["protocol"] == "thermobridge-pi-v7":
        from scripts.tune_pi import controller

        return controller(p, arm)
    return p["fixed_controller"]


def audit(key, p, data, revision, protocol_file=PROTOCOL):
    cid, mv, arm = key
    case = next(c for c in p["evaluation"] if c["id"] == cid)
    m, record, manifest = (
        json.loads(data[name])
        for name in ("metrics.json", "startup.json", "manifest.json")
    )
    require(
        manifest["source_commit"] == revision
        and manifest["status"] == "complete"
        and manifest["run_id"] == m["run_id"],
        "source or run identity",
    )
    require(
        manifest["input_sha256"][protocol_file.resolve().relative_to(ROOT).as_posix()]
        == sha256_file(protocol_file),
        "protocol",
    )
    for path, checksum in manifest["input_sha256"].items():
        if path.startswith(("rtl/", "configs/", "src/", "tb/")):
            require(sha256_file(ROOT / path) == checksum, "source mismatch " + path)
    require(
        set(manifest["tool_versions"]) >= {"python", "iverilog", "cocotb"},
        "tool versions",
    )
    outputs = {Path(k).name: v for k, v in manifest["outputs"].items()}
    for name in ("trace.csv", "metrics.json", "startup.json", "run.log"):
        require(digest(data[name]) == outputs[name], name)
    require(
        b"RTL-in-loop trace saved:" in data["simulation.log"],
        "incomplete simulator log",
    )
    require(
        m["scenario_id"] == cid
        and m["arm"] == arm
        and m["heater_voltage_v"] == mv / 1000
        and m["seed"] == case["seed"] == manifest["seed"],
        "case metadata",
    )
    device, nominal = model_configs(case)
    require(
        record == startup(device, nominal, case, p["arms"][arm], p["policy"]),
        "startup replay",
    )
    decision = record["decision"]
    require(m["status"] == decision["status"], "startup status")
    trace = list(csv.DictReader(io.StringIO(data["trace.csv"].decode())))
    ready = m["status"] == "ready"
    programmed = case.get("programmed", case["delay_samples"])
    if ready:
        r = m["readout"]
        require(
            [r["gain"], round(r["reference_v"] * 1e6)] == decision["setting"]
            and [r["calibration_gain_q14"], r["calibration_offset_q6"]]
            == decision["registers"],
            "applied setting",
        )
        require(
            m["case"] == case
            and m["control_dt_s"] == 0.001
            and m["control_div_clock_cycles"] == 32
            and all(m[k] == v for k, v in gains(p, arm).items() if k != "calibration_c")
            and r["calibration_c"] == [45, 70],
            "controller",
        )
        require(len(trace) == 238, "cycle duration")
        for i, sample in enumerate(trace):
            require(
                sample["phase"]
                == ("warmup" if i < 106 else "hold" if i < 159 else "cooldown")
                and int(sample["post_step"]) == int(132 <= i < 159)
                and float(sample["setpoint_c"])
                == case["initial_setpoint_c"] + (case["step_c"] if i >= 132 else 0),
                "schedule",
            )
        replay_cycle(trace, case, mv, device, decision["setting"])
        verify_trace(trace, m, p["robustness"])
        if p["protocol"] in (
            "thermobridge-pi-v7",
            "thermobridge-predictor-v8",
            "thermobridge-robustness-v9",
            "thermobridge-age-v10",
            "thermobridge-timestamp-v11",
            "thermobridge-fallback-v12",
        ):
            from scripts.run_rtl_pi import check_duty

            require(
                m["protocol"] == p["protocol"] and not m["training_only"],
                "evaluation protocol",
            )
            if arm in ("timestamp", "fixed"):
                from scripts.run_v11 import audit_time

                audit_time(
                    trace, case, m, manifest, decision["registers"], gains(p, arm)
                )
            elif arm == "adaptive":
                from scripts.run_v10 import audit_age

                audit_age(
                    trace, case, m, manifest, decision["registers"], gains(p, arm)
                )
            elif arm == "predictor":
                from scripts.run_rtl_predictor import check_feedback, verify_top

                verify_top(
                    manifest["input_sha256"][
                        f"build/rtl-experiment/{m['run_id']}/thermobridge_v8.sv"
                    ],
                    programmed,
                )

                check_feedback(
                    trace,
                    decision["registers"],
                    gains(p, arm),
                    programmed,
                    m["feedback_q6"],
                )
            else:
                check_duty(trace, decision["registers"], gains(p, arm))
        checks = gates(m, p["engineering_limits"])
    else:
        require(
            not trace
            and m["sample_count"]
            == m["energy_total_j"]
            == m["powered_fault_count"]
            == 0
            and m["interlock"] == [[0, 0]] * 32
            and all(
                m[k] is None
                for k in (
                    "rmse_hold_c",
                    "overshoot_hold_c",
                    "settling_time_after_step_s",
                )
            ),
            "interlock",
        )
        checks = {}
    gain, uv = decision["setting"] or (None, None)
    extra = {}
    if "ages" in case:
        from scripts.run_v9 import diagnostics

        extra = diagnostics(case, mv, trace, m)
        if "missing" in case:
            modes = [item[2] for item in m.get("age_log", [])]
            extra.update(
                qualified=modes.count(1), held=modes.count(2), fallback=modes.count(0)
            )
            if "no_stamp" in case:
                extra["stamped"] = modes.count(3)
            if arm in ("adaptive", "timestamp", "fixed"):
                extra["programmed"] = "dynamic"
    return {
        **extra,
        **(
            {
                "matched": case.get("matched"),
                **{k: v for k, v in gains(p, arm).items() if k != "calibration_c"},
            }
            if p["protocol"]
            in (
                "thermobridge-pi-v7",
                "thermobridge-predictor-v8",
                "thermobridge-robustness-v9",
                "thermobridge-age-v10",
                "thermobridge-timestamp-v11",
                "thermobridge-fallback-v12",
            )
            else {}
        ),
        "case": cid,
        "profile": case["scenario"],
        "seed": m["seed"],
        "mv": mv,
        "arm": arm,
        "run_id": m["run_id"],
        "status": m["status"],
        "reason": decision["reason"],
        "gain": gain,
        "reference_uv": uv,
        "startup_s": record["bias"]["duration_s"],
        "startup_j": record["bias"]["energy_j"],
        "first_code": int(trace[0]["adc_code"]) if ready else None,
        "rmse": m["rmse_hold_c"],
        "overshoot": m["overshoot_hold_c"],
        "faults": m["powered_fault_count"],
        "settling_s": m["settling_time_after_step_s"],
        "energy_j": m["energy_total_j"],
        "sensing_j": m.get("sensing_energy_j"),
        "passed": ready and all(checks.values()),
        "failures": " ".join(k for k, v in checks.items() if not v)
        if ready
        else m["status"],
    }


def contrast(left, right):
    require(left.keys() == right.keys(), "unpaired cases")
    wins = sum(left[k] and not right[k] for k in left)
    losses = sum(right[k] and not left[k] for k in left)
    return {
        "wins": wins,
        "losses": losses,
        "ties": len(left) - wins - losses,
        "n": len(left),
    }


def summarize(rows):
    results = {}
    for mv in sorted({r["mv"] for r in rows}):
        groups = {
            a: {r["case"]: r for r in rows if r["arm"] == a and r["mv"] == mv}
            for a in ("C1", "C2", "C3", "C4")
        }
        flags = {a: {k: r["passed"] for k, r in g.items()} for a, g in groups.items()}
        stats = results[str(mv)] = {}
        for a, g in groups.items():
            fractions = {
                name: mean(r["passed"] for r in g.values() if r["profile"] == name)
                for name in sorted({r["profile"] for r in g.values()})
            }
            stats[a] = {
                "passes": sum(flags[a].values()),
                "profiles": fractions,
                "equal_profile_rate": mean(fractions.values()),
            }
        for a, b in [("C2", "C1"), ("C4", "C3"), ("C3", "C1"), ("C4", "C2")]:
            pair = stats[a + "-" + b] = contrast(flags[a], flags[b])
            paired = [
                (r, groups[b][k])
                for k, r in groups[a].items()
                if r["status"] == groups[b][k]["status"] == "ready"
            ]
            pair["cycles"] = len(paired)
            for metric in ("rmse", "overshoot", "energy_j", "sensing_j"):
                pair[metric] = (
                    mean(x[metric] - y[metric] for x, y in paired) if paired else None
                )
        stats["interaction"] = mean(
            flags["C4"][k] - flags["C3"][k] - flags["C2"][k] + flags["C1"][k]
            for k in flags["C1"]
        )
    return results


def table(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def folder(key):
    return "/".join(map(str, key)) + "/"


def verify(report, protocol_file=PROTOCOL, protocol_digest=DIGEST, summary=summarize):
    require(sha256_file(protocol_file) == protocol_digest, "modified frozen study")
    p, index = json.loads(protocol_file.read_text()), json.loads(report.read_text())
    archive = report.with_name(report.stem + "_raw.zip")
    require(sha256_file(archive) == index["sha256"], "archive hash")
    rows = []
    with ZipFile(archive) as z:
        require(
            sorted(z.namelist())
            == sorted(folder(k) + f for k in slots(p) for f in FILES),
            "archive membership",
        )
        baselines = {}
        age_controls = {}
        for k in slots(p):
            data = {f: z.read(folder(k) + f) for f in FILES}
            rows.append(audit(k, p, data, index["revision"], protocol_file))
            if "age_pattern" in rows[-1] and k[2] == "baseline":
                row = rows[-1]
                key = row["profile"], row["mv"], row["age_pattern"]
                require(
                    baselines.setdefault(key, data["trace.csv"]) == data["trace.csv"],
                    "programmed delay affected baseline",
                )
            if p["protocol"] == "thermobridge-fallback-v12":
                from scripts.run_v12 import verify_controls
                verify_controls(rows[-1], data["trace.csv"], age_controls)
                continue
            if "stamped" in rows[-1]:
                from scripts.run_v11 import verify_controls

                verify_controls(rows[-1], data["trace.csv"], age_controls)
                continue
            if "held" in rows[-1] and rows[-1]["timing"] in (
                "three",
                "burst",
                "absent",
            ):
                row = rows[-1]
                if row["arm"] == "predictor" or row["timing"] != "absent":
                    key = row["profile"], row["mv"], row["arm"]
                    require(
                        age_controls.setdefault(key, data["trace.csv"])
                        == data["trace.csv"],
                        "unexpected effect of metadata loss on held or fixed control",
                    )
            if k[2] == "adaptive" and rows[-1]["timing"] in ("absent", "two", "jitter"):
                require(
                    data["trace.csv"]
                    == z.read(folder((*k[:2], "predictor")) + "trace.csv"),
                    "fixed fallback equivalence",
                )
            if k[2] != "predictor":
                continue
            case = json.loads(data["metrics.json"])["case"]
            if case.get("programmed", case["delay_samples"]) == 1:
                require(
                    data["trace.csv"]
                    == z.read(folder((*k[:2], "baseline")) + "trace.csv"),
                    "one-sample bypass",
                )
    check_keys([(r["case"], r["mv"], r["arm"]) for r in rows], p)
    require(len({r["run_id"] for r in rows}) == len(rows), "duplicate runs")
    for case in p["evaluation"]:
        choices = {
            (r["gain"], r["reference_uv"])
            for r in rows
            if r["case"] == case["id"] and p["arms"][r["arm"]]["programmable"]
        }
        require(len(choices) == 1, "unmatched startup choices")
    require(
        summary(rows) == index["summary"]
        and report.with_suffix(".csv").read_text() == table(rows),
        "derived results",
    )
    print(
        f"Verified {len(rows)} slots, startup decisions, RTL evidence and paired results."
    )


def run(
    resume,
    workers,
    report=REPORT,
    protocol_file=PROTOCOL,
    protocol_digest=DIGEST,
    summary=summarize,
):
    require(sha256_file(protocol_file) == protocol_digest, "modified frozen study")
    p = json.loads(protocol_file.read_text())
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "HEAD",
            "--",
            "src",
            "tb",
            "rtl",
            "scripts",
            "configs",
        ],
        check=True,
    )
    cache = {
        "rtl_study_v6": "readout",
        "rtl_study_v7": "pi",
        "rtl_study_v8": "predictor",
        "rtl_study_v9": "v9",
        "rtl_study_v10": "v10",
        "rtl_study_v11": "v11",
        "rtl_study_v12": "v12",
    }
    root = ROOT / "build" / cache[protocol_file.stem] / revision
    root.mkdir(parents=True, exist_ok=True)

    def trial(key):
        cid, mv, arm = key
        work = root / folder(key)
        work.mkdir(parents=True, exist_ok=True)
        marker = work / "complete.json"
        if resume and marker.exists():
            cached = json.loads(marker.read_text())
            data = {f: (work / cached["attempt"] / f).read_bytes() for f in FILES}
            require(
                {f: digest(v) for f, v in data.items()} == cached["hashes"],
                "cache mismatch",
            )
        else:
            attempt = Path(mkdtemp(dir=work))
            case = next(c for c in p["evaluation"] if c["id"] == cid)
            metrics = run_trial(
                case,
                dict(gains(p, arm), heater_v=mv / 1000, arm=arm),
                f"{arm}-{mv}",
                protocol_file,
                attempt,
            )
            source = ROOT / "results/raw/experiments" / metrics["run_id"]
            log = next(attempt.glob("*.log"))
            for f in FILES:
                content = (log if f == "simulation.log" else source / f).read_bytes()
                (attempt / f).write_bytes(content)
            data = {f: (attempt / f).read_bytes() for f in FILES}
            row = audit(key, p, data, revision, protocol_file)
            dump(
                marker,
                {
                    "attempt": attempt.name,
                    "hashes": {f: digest(v) for f, v in data.items()},
                },
            )
            return row, data
        return audit(key, p, data, revision, protocol_file), data

    rows = []
    staging = Path(mkdtemp(dir=root)) / report.name
    archive = staging.with_name(staging.stem + "_raw.zip")
    with ZipFile(archive, "w", ZIP_DEFLATED) as z, ThreadPoolExecutor(workers) as pool:
        for key, (row, data) in zip(slots(p), pool.map(trial, slots(p)), strict=True):
            rows.append(row)
            for name, content in data.items():
                z.writestr(folder(key) + name, content)
            if len(rows) % 20 == 0:
                print(len(rows), "slots audited", flush=True)
    staging.with_suffix(".csv").write_text(table(rows))
    dump(
        staging,
        {
            "revision": revision,
            "sha256": sha256_file(archive),
            "summary": summary(rows),
        },
    )
    verify(staging, protocol_file, protocol_digest, summary)
    for path in (archive, staging.with_suffix(".csv"), staging):
        path.replace(report.parent / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for option in ("run", "resume", "verify"):
        modes.add_argument("--" + option, action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.verify:
        verify(REPORT)
    else:
        run(args.resume, args.workers)
