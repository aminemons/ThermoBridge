import json
import subprocess
from pathlib import Path

import pytest

from scripts.run_manifest import sha256_file
from scripts.run_rtl_predictor import variant
from scripts.run_rtl_readout import slots
from scripts.run_v9 import DIGEST, PROTOCOL, ideal_rmse, summary


def test_frozen_factorial():
    p = json.loads(PROTOCOL.read_text())
    old = json.loads(Path("configs/rtl_study_v8.json").read_text())
    assert sha256_file(PROTOCOL) == DIGEST
    assert not p["training"]
    for k in ("fixed_controller", "arms", "policy", "engineering_limits", "predictor"):
        assert p[k] == old[k]
    assert len(slots(p)) == len(set(slots(p))) == 912
    assert not {c["seed"] for c in p["evaluation"]} & {
        c["seed"] for c in old["evaluation"]
    }
    for case in p["evaluation"]:
        ages = case["ages"]
        assert max(ages) == case["delay_samples"]
        assert all(
            1 <= a <= 3 and abs(a - b) <= 1 for a, b in zip(ages, ages[1:] + ages[:1])
        )
        assert ideal_rmse(case, 150) > ideal_rmse(case, 180)


def test_jitter_reuses_original_conversion(monkeypatch):
    from dataclasses import replace

    from src.sensing import HeaterReadout, ReadoutConfig
    from tb.v9_bridge import VariableAgeReadout

    ages = [2, 3, 2, 1, 2]
    monkeypatch.setenv("THERMO_RTL_CASE_JSON", json.dumps({"ages": ages}))
    config = ReadoutConfig(delay_samples=3, noise_rms_v=0.002)
    sensor = VariableAgeReadout(config, 7)
    raw = HeaterReadout(replace(config, delay_samples=0), 7)
    values = [raw.sample(t, 1) for t in range(25, 38)]
    actual = [sensor.sample(t, 1) for t in range(25, 38)]
    assert not any(x.valid for x in actual[:3])
    assert actual[3:] == [values[i + 3 - age] for i, age in enumerate(ages * 2)]


def test_acceptance_boundaries():
    rows = [
        {
            "arm": arm,
            "profile": "E01_nominal" if i == 0 else "test",
            "mv": 180,
            "case": i,
            "timing": "matched2",
            "passed": True,
            "faults": 0,
        }
        for i in range(20)
        for arm in ("baseline", "predictor")
    ]
    rows[-1]["passed"] = False
    assert summary(rows)["matrix_pass"]
    rows[-3]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[-3]["passed"] = rows[-1]["passed"] = True
    rows[1]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[1]["passed"] = True
    rows[0]["faults"] = 1
    assert not summary(rows)["matrix_pass"]


@pytest.mark.parametrize("delay", [2, 3])
def test_trip_clear_reprime(tmp_path, delay):
    top = variant(tmp_path, delay)
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DSYNTHESIS",
            "-s",
            "fault_bench",
            "-o",
            tmp_path / "faults",
            "rtl/delay_predictor.sv",
            top,
            "tb/predictor_faults.sv",
        ],
        check=True,
    )
    subprocess.run(["vvp", "faults"], cwd=tmp_path, check=True, timeout=10)
