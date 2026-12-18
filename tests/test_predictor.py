import json
from pathlib import Path


def test_frozen():
    p = json.loads(Path("configs/rtl_study_v8.json").read_text())
    old = json.loads(Path("configs/rtl_study_v7.json").read_text())
    assert (
        p["fixed_controller"]
        == json.loads(Path("configs/rtl_pi_v7.json").read_text())["controller"]
    )
    assert not p["training"] and len(p["evaluation"]) == 51
    assert set(p["arms"]) == {"baseline", "predictor"}
    assert p["arms"]["predictor"] == p["arms"]["baseline"] == old["arms"]["tuned"]
    for x, y in zip(p["evaluation"], old["evaluation"], strict=True):
        expected = dict(
            y, seed=y["seed"] + 10000, id="p_" + y["id"], initial_setpoint_c=53.5
        )
        if "matched" in y:
            expected["matched"] = "p_" + y["matched"]
        assert x == expected


import random
import subprocess

import pytest

from src.control.predictor import Predictor


@pytest.mark.parametrize("delay", [1, 2, 3])
def test_alignment(delay):
    model = Predictor(delay)
    for duty in (10, 20, 40):
        assert model.sample(100, duty) == 100
    assert model.sample(105, 80) == {1: 105, 2: 130, 3: 155}[delay]
    assert model.sample(32767, 0) == 32767
    assert model.sample(-32768, 0) == -32768
    assert model.sample(99, 0, False) == 99
    assert model.sample(100, 40) == 100


@pytest.mark.parametrize("delay", [1, 2, 3])
def test_rtl(tmp_path, delay):
    rng = random.Random(8008)
    model = Predictor(delay)
    vectors = []
    for i in range(1000):
        valid = i % 31 != 0
        y = rng.randrange(-32768, 32768) if i % 2 else 2000 + rng.randrange(-40, 41)
        u = rng.randrange(257)
        vectors.append(f"{y} {u} {int(valid)} {model.sample(y, u, valid)}")
    (tmp_path / "vectors").write_text("\n".join(vectors) + "\n")
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            f"-Pbench.DELAY={delay}",
            "-s",
            "bench",
            "-o",
            tmp_path / "sim",
            "rtl/delay_predictor.sv",
            "tb/predictor_vectors.sv",
        ],
        check=True,
    )
    subprocess.run(["vvp", "sim"], cwd=tmp_path, check=True, timeout=10)


def test_integrated_source(tmp_path):
    from scripts.run_rtl_predictor import variant

    path = variant(tmp_path, 3)
    source = path.read_text()
    assert "if (calibrated_temp >= active_limit)" in source
    assert "temp_q6 <= calibrated_temp;" in source
    assert "$signed({feedback_q6[15], feedback_q6})" in source
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DSYNTHESIS",
            "-s",
            "thermobridge_top",
            "-o",
            tmp_path / "core",
            "rtl/delay_predictor.sv",
            path,
        ],
        check=True,
    )
    with pytest.raises(ValueError):
        variant(tmp_path, 4)


def test_feedback_replay():
    from scripts.run_rtl_predictor import check_feedback

    row = {
        "sample_valid": "1",
        "adc_code": "1600",
        "estimated_temp_c": "25",
        "setpoint_c": "53.5",
        "duty_q8": "256",
        "fault_cause": "0",
    }
    with pytest.raises(ValueError, match="feedback"):
        check_feedback(
            [row], [16384, 0], {"kp_q14": 1152, "ki_per_sample_q14": 48}, 3, [1601]
        )


def test_raw_trips(tmp_path):
    from scripts.run_rtl_predictor import variant

    top = variant(tmp_path, 3)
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


def test_top_digest(tmp_path):
    from scripts.run_manifest import sha256_file
    from scripts.run_rtl_predictor import variant, verify_top

    digest = sha256_file(variant(tmp_path, 3))
    verify_top(digest, 3)
    with pytest.raises(ValueError, match="top"):
        verify_top(digest, 2)
