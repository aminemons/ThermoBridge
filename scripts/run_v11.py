"""Frozen v11 paired timestamp and blind fallback study."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_manifest import sha256_file
from scripts.run_rtl_predictor import check_feedback, instrument
from scripts.run_rtl_readout import FILES, audit, folder, require, run, slots, verify
from scripts.run_v10 import AgeFilter
from src.control.fixed_point import sat

DIGEST = "36726f94013da6d87002f07ae73af7b824efb89f67cbd6a4d9f486d267162140"
PROTOCOL = ROOT / "configs/rtl_study_v11.json"
REPORT = ROOT / "reports/rtl_study_v11.json"


def source():
    top = instrument((ROOT / "rtl/v11_feedback.svh").read_text())
    anchor = "    input  wire                  adc_valid,"
    require(top.count(anchor) == 1, "ADC port")
    return top.replace(
        anchor,
        anchor
        + """
    input wire [1:0] adc_age,
    input wire [7:0] sample_tick, adc_stamp,
    input wire stamp_valid,""",
    )


def variant(build):
    build.mkdir(parents=True, exist_ok=True)
    path = build / "thermobridge_v11.sv"
    path.write_text(source())
    return path


class TimeModel:
    fixed = False

    def __init__(self):
        self.tags = AgeFilter()
        self.history = []
        self.last = 0
        self.rate = 0
        self.previous = None

    def update(self, temp, duty, valid, tag, now, stamp, present, code):
        legacy, mode = self.tags.sample(tag, valid)
        if not valid:
            self.__init__()
            return 0, 0, temp
        age = (now - stamp) % 256
        gap = 1
        if self.previous and (now - self.previous[0]) % 256 == 1:
            gap = (stamp - self.previous[1]) % 256
        trusted = (
            present and 1 <= age <= 3 and gap <= 3 and (gap or code == self.previous[2])
        )
        u = ([0] * 3 + self.history)[-3:]
        slope = temp - self.last
        d2 = slope + u[2] - u[1]
        d3 = 2 * slope + sum(u[1:]) - 2 * u[0]
        if trusted:
            mode = 3
            selected = age
            if gap:
                stop = 4 - age
                net = slope - sum(u[stop - gap : stop])
                self.rate = int(net / 3) if gap == 3 else net // gap
            correction = self.rate * (age - 1) + sum(u[4 - age :])
            self.previous = (now, stamp, code)
        else:
            selected = legacy if mode else 0
            correction = [d2 if self.fixed else (3 * d2 + d3) // 4, 0, d2, d3][selected]
            self.previous = None
        result = (
            sat(temp + max(-384, min(384, correction)), 16)
            if len(self.history) == 3
            else temp
        )
        self.history = self.history[-2:] + [max(1, duty)]
        self.last = temp
        return selected, mode, result


class Replay:
    def __init__(self, case, rows, log):
        self.model = TimeModel()
        self.case = case
        self.rows = iter(rows)
        self.log = log
        self.i = 0

    def sample(self, temp, duty, valid):
        row = next(self.rows)
        if row["sample_valid"] != "1":
            return self.model.update(temp, duty, False, 0, 0, 0, 0, 0)[2]
        i = self.i
        self.i += 1
        c = self.case

        def active(key):
            return bool(c[key]) and i in range(*c[key])

        age = c["ages"][i % len(c["ages"])]
        tag = 0 if active("missing") else c["wrong_tag"] or age
        now = (128 + i) % 256
        stamp = (now - age + c.get("offset_ticks", 8) * active("bad_stamp")) % 256
        present = int(not active("no_stamp"))
        sel, mode, result = self.model.update(
            temp, duty, valid, tag, now, stamp, present, int(row["adc_code"])
        )
        require(
            self.log[i] == [tag, sel, mode, now, stamp, present],
            "timestamp or fallback mismatch",
        )
        return result


def audit_time(trace, case, m, manifest, registers, gains):
    key = f"build/rtl-experiment/{m['run_id']}/thermobridge_v11.sv"
    require(
        manifest["input_sha256"][key] == hashlib.sha256(source().encode()).hexdigest(),
        "timestamp top",
    )
    log = m["age_log"]
    require(len(log) == len(m["feedback_q6"]), "timestamp count")
    replay = Replay(case, trace, log)
    if m["arm"] == "fixed":
        from scripts.run_v12 import predictor_source

        path = f"build/rtl-experiment/{m['run_id']}/fixed_predictor.sv"
        require(
            manifest["input_sha256"][path]
            == hashlib.sha256(predictor_source().encode()).hexdigest(),
            "fixed predictor",
        )
        replay.model.fixed = True
    check_feedback(trace, registers, gains, None, m["feedback_q6"], model=replay)


def verify_controls(row, trace, controls):
    """Identical plant, timing and effective prediction must give identical traces."""
    timing = row["timing"]
    if row["arm"] == "timestamp":
        timing = {"no_tag": "three", "wrong_tag": "two"}.get(timing, timing)
    elif timing in ("no_tag", "blind3"):
        timing = "untagged"
    if timing == "bad_stamp":
        timing = "three"
    if timing in ("one", "two", "three", "untagged"):
        key = row["profile"], row["mv"], timing
        actual = hashlib.sha256(trace).digest()
        require(
            controls.setdefault(key, actual) == actual, "paired timing control mismatch"
        )


def summary(
    rows, protocol=PROTOCOL, baseline="adaptive", candidate="timestamp", reference="v10"
):
    p = json.loads(protocol.read_text())
    base = {(r["case"], r["mv"]): r["passed"] for r in rows if r["arm"] == baseline}
    adaptive = [r for r in rows if r["arm"] == candidate]

    def counts(group):
        pairs = [(base[r["case"], r["mv"]], r["passed"]) for r in group]
        return {
            "n": len(pairs),
            reference: sum(a for a, b in pairs),
            candidate: sum(b for a, b in pairs),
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
        "matrix_pass": stats[candidate] * 100 >= p["minimum_percent"] * stats["n"]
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


def verify_repeat(
    report=REPORT,
    protocol_file=PROTOCOL,
    revision="ee8be3925a87a7038212dc8b8abfe9ca829f0775",
    digest="3414fd019bb8fc7fce0d4bcfe8a1a77196bb4dffb561a5ed1f6d1398e07044c7",
):
    """Replay an independent clean checkout, excluding only per-run metadata."""
    protocol = json.loads(protocol_file.read_text())
    repeat = report.with_name(report.stem + "_repeat.zip")
    require(sha256_file(repeat) == digest, "repeat archive hash")
    keys = [
        k for k in slots(protocol) if k[1] == 180 and k[0].startswith(("s01_", "s20_"))
    ]
    with (
        ZipFile(repeat) as z,
        ZipFile(report.with_name(report.stem + "_raw.zip")) as original,
    ):
        require(
            sorted(z.namelist()) == sorted(folder(k) + f for k in keys for f in FILES),
            "repeat membership",
        )
        for k in keys:
            data = {f: z.read(folder(k) + f) for f in FILES}
            audit(k, protocol, data, revision, protocol_file)
            for f in ("trace.csv", "startup.json"):
                require(data[f] == original.read(folder(k) + f), "repeat " + f)
            first = json.loads(original.read(folder(k) + "metrics.json"))
            second = json.loads(data["metrics.json"])
            require(
                first.pop("run_id") != second.pop("run_id") and first == second,
                "repeat metrics",
            )
    print(f"Verified {len(keys)} repeat traces, startup records and metrics.")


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
        verify_repeat()
    else:
        run(args.resume, args.workers, REPORT, PROTOCOL, DIGEST, summary)
    print(json.loads(REPORT.read_text())["summary"])
