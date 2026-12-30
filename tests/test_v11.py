import itertools
import json
import random
import subprocess
from pathlib import Path

from scripts.run_manifest import sha256_file
from scripts.run_rtl_readout import slots
from scripts.run_v11 import DIGEST, PROTOCOL, TimeModel, summary, variant


def test_frozen():
    p = json.loads(PROTOCOL.read_text())
    old = json.loads(Path("configs/rtl_study_v10.json").read_text())
    assert sha256_file(PROTOCOL) == DIGEST
    assert not p["training"]
    assert len(slots(p)) == len(set(slots(p))) == 1672
    assert not {c["seed"] for c in p["evaluation"]} & {
        c["seed"] for c in old["evaluation"]
    }
    assert p["arms"]["timestamp"] == p["arms"]["adaptive"] == old["arms"]["adaptive"]
    for key in (
        "fixed_controller",
        "policy",
        "primary_mv",
        "minimum_percent",
        "engineering_limits",
    ):
        assert p[key] == old[key]
    for c in p["evaluation"]:
        assert max(c["ages"]) == c["delay_samples"]
        ages = (c["ages"] * 159)[:159]
        assert all(1 <= a <= 3 for a in ages)
        assert all(b - a <= 1 for a, b in itertools.pairwise(ages))


def test_wrap_repeat_skip_and_bad_sequence():
    m = TimeModel()

    def step(now, stamp, code):
        return m.update(code, 100, True, 0, now, stamp, True, code)

    assert step(254, 253, 80) == (1, 3, 80)
    assert step(255, 254, 90) == (1, 3, 90)
    assert step(0, 255, 100) == (1, 3, 100)
    assert step(1, 255, 100) == (2, 3, 110)
    assert step(2, 255, 100) == (3, 3, 120)
    assert step(3, 1, 120) == (2, 3, 130)
    assert step(4, 1, 121)[:2] == (0, 0)
    assert step(5, 4, 140)[:2] == (1, 3)
    assert step(6, 3, 130)[:2] == (0, 0)
    assert step(7, 8, 155)[:2] == (0, 0)


def test_tag_hold_then_blind():
    m = TimeModel()
    modes = [
        m.update(200, 100, True, t, 0, 0, False, 100)[:2] for t in [3, 3, 3, 0, 0, 0, 0]
    ]
    assert modes == [(0, 0), (0, 0), (3, 1), (3, 2), (3, 2), (3, 2), (0, 0)]
    assert m.update(240, 100, True, 0, 0, 0, False, 120) == (0, 0, 290)
    assert m.update(1, 1, False, 3, 10, 7, True, 1) == (0, 0, 1)


def simulate(folder, top, *files, predictor="rtl/time_predictor.sv"):
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DSYNTHESIS",
            "-DTIME_TEST",
            "-s",
            top,
            "-o",
            folder / "test",
            "rtl/age_selector.sv",
            predictor,
            *files,
        ],
        check=True,
    )
    subprocess.run(["vvp", "test"], cwd=folder, check=True, timeout=15)


def test_vectors(tmp_path):
    vectors(tmp_path, TimeModel(), "rtl/time_predictor.sv")


def vectors(tmp_path, model, predictor):
    rng = random.Random(71100)
    lines = []
    now = 253
    for i in range(8192):
        tick = int(i % 17 != 0)
        valid = int(i % 71 != 0)
        age = rng.choice([1, 2, 3, 1, 2, 3, 0, 4, -1])
        stamp = (now - age) % 256
        tag = rng.randrange(4) if i % 16 < 8 else 3
        present = int(i % 10 < 8)
        code = (stamp * 3 + 500) if i % 3 else rng.randrange(4096)
        temp = code if i % 7 else rng.randint(-32768, 32767)
        duty = rng.randrange(257)
        expected = (
            model.update(temp, duty, valid, tag, now, stamp, present, code)
            if tick
            else (0, 0, 0)
        )
        lines.append(
            " ".join(
                map(
                    str,
                    [
                        tick,
                        valid,
                        tag,
                        now,
                        stamp,
                        present,
                        code,
                        temp,
                        duty,
                        *expected,
                    ],
                )
            )
        )
        now = (now + tick) % 256
    (tmp_path / "vectors").write_text("\n".join(lines) + "\n")
    simulate(tmp_path, "time_bench", "tb/time_vectors.sv", predictor=predictor)


def test_faults(tmp_path):
    simulate(tmp_path, "fault_bench", variant(tmp_path), "tb/predictor_faults.sv")


def test_gate():
    rows = [
        {
            "case": i,
            "mv": 180 if i < 20 else 150,
            "profile": "E01_nominal",
            "timing": "one" if i == 0 else "blind3",
            "arm": arm,
            "faults": 0,
            "passed": arm == "adaptive" or i < 19,
        }
        for i in range(21)
        for arm in ("adaptive", "timestamp")
    ]
    assert summary(rows)["matrix_pass"]
    rows[-5]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[-5]["passed"] = rows[-3]["passed"] = True
    rows[1]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[1]["passed"] = True
    rows[-1]["faults"] = 1
    assert not summary(rows)["matrix_pass"]


def test_trace_controls():
    import pytest

    from scripts.run_v11 import verify_controls

    row = {"profile": "E01", "mv": 180, "timing": "two", "arm": "adaptive"}
    controls = {}
    verify_controls(row, b"control", controls)
    row.update(arm="timestamp", timing="wrong_tag")
    verify_controls(row, b"control", controls)
    with pytest.raises(ValueError, match="paired timing"):
        verify_controls(row, b"different", controls)
