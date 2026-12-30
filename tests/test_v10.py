import json
import random
import subprocess
from pathlib import Path

from scripts.run_manifest import sha256_file
from scripts.run_rtl_readout import slots
from scripts.run_v10 import DIGEST, PROTOCOL, AgeFilter, summary, variant


def test_protocol():
    p = json.loads(PROTOCOL.read_text())
    old = json.loads(Path("configs/rtl_study_v9.json").read_text())
    assert sha256_file(PROTOCOL) == DIGEST
    assert not p["training"]
    assert len(set(slots(p))) == len(slots(p)) == 912
    for field in (
        "fixed_controller",
        "policy",
        "primary_mv",
        "engineering_limits",
        "minimum_percent",
    ):
        assert p[field] == old[field]
    assert not {c["seed"] for c in p["evaluation"]} & {
        c["seed"] for c in old["evaluation"]
    }
    assert p["arms"]["predictor"] == p["arms"]["adaptive"]
    assert all(
        c["programmed"] == 2 and max(c["ages"]) == c["delay_samples"]
        for c in p["evaluation"]
    )


def test_age_expiry_and_recovery():
    filt = AgeFilter()
    fallback = (2, 0)
    assert [filt.sample(t) for t in [3, 3, 3, 0, 0, 0, 0, 3, 3, 3, 1, 1, 1]] == [
        fallback,
        fallback,
        (3, 1),
        (3, 2),
        (3, 2),
        (3, 2),
        fallback,
        fallback,
        fallback,
        (3, 1),
        fallback,
        fallback,
        (1, 1),
    ]
    assert filt.sample(1, False) == fallback
    assert filt.sample(0) == fallback
    assert [filt.sample(t) for t in [1, 1, 0, 1]] == [fallback] * 4


def simulate(folder, bench, *files):
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DSYNTHESIS",
            "-DAGE_TEST",
            "-s",
            bench,
            "-o",
            folder / "test",
            "rtl/age_selector.sv",
            *files,
        ],
        check=True,
    )
    subprocess.run(["vvp", "test"], cwd=folder, check=True, timeout=10)


def test_rtl_transitions(tmp_path):
    rng = random.Random(61000)
    filt = AgeFilter()
    lines = []
    for i in range(4096):
        tick = int(i % 11 != 10)
        valid = int(i % 53 != 52)
        tag = (
            rng.randrange(4)
            if i % 32 >= 16
            else [3, 3, 3, 0, 0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3][i % 32]
        )
        selected, mode = filt.sample(tag, valid) if tick else (0, 0)
        lines.append(f"{tick} {valid} {tag} {selected} {mode}")
    (tmp_path / "vectors").write_text("\n".join(lines) + "\n")
    simulate(tmp_path, "age_bench", "tb/age_vectors.sv")


def test_raw_faults_and_recovery(tmp_path):
    simulate(
        tmp_path,
        "fault_bench",
        "rtl/delay_predictor.sv",
        variant(tmp_path),
        "tb/predictor_faults.sv",
    )


def test_gate_includes_absent_and_excludes_low_voltage_tracking():
    rows = [
        {
            "case": i,
            "mv": 180 if i < 20 else 150,
            "profile": "E01_nominal",
            "timing": "one" if i == 0 else "absent",
            "arm": arm,
            "faults": 0,
            "passed": arm == "predictor" or i < 19,
        }
        for i in range(21)
        for arm in ("predictor", "adaptive")
    ]
    assert summary(rows)["matrix_pass"]
    rows[-1]["faults"] = 1
    assert not summary(rows)["matrix_pass"]
    rows[-1]["faults"] = 0
    rows[-5]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[-5]["passed"] = rows[-3]["passed"] = True
    rows[1]["passed"] = False
    assert not summary(rows)["matrix_pass"]
