from dataclasses import replace
from pathlib import Path
from src.control.fixed_point import calibrate
from src.sensing.calibration import calibration_coefficients
from src.sensing.ranging import FIXED, characterize
from src.sensing.ranging import choose
from src.sensing.ranging import fit_entry
from src.sensing.ranging import probe
from src.sensing.readout import HeaterReadout, ReadoutConfig
import json
import pytest


@pytest.mark.parametrize(
    "a,b", [(0, 2000), (1000, 4095), (2000, 1000), (1000, 1000), (1000, 1001)]
)
def test_bad_entry(a, b):
    with pytest.raises(ValueError):
        fit_entry([a] * 16, [b] * 16)


def test_hidden_rail():
    with pytest.raises(ValueError):
        fit_entry([1000] * 15 + [0], [2000] * 16)


def test_registers():
    g, o = fit_entry([1000] * 16, [2000] * 16)
    for code, c in [(1000, 45), (2000, 70)]:
        assert abs(calibrate(code, g, o) - c * 64) <= 1


POLICY = json.loads(Path("configs/rtl_study_v6.json").read_text())["policy"]
CFG = ReadoutConfig(
    excitation_v=0.018,
    front_end_gain=800,
    front_end_reference_v=0.0086,
    delay_samples=2,
)


def test_factory():
    base = characterize(CFG, POLICY, 1)
    legacy = HeaterReadout(replace(CFG, delay_samples=0))
    assert base[FIXED]["registers"] == list(
        calibration_coefficients(
            legacy.sample(45, 1).code, legacy.sample(70, 1).code, 45, 70
        )
    )
    varied = characterize(replace(CFG, r0_ohm=14.4), POLICY, 1)
    assert varied[FIXED]["registers"] != base[FIXED]["registers"]
    assert any("reason" in row for row in varied.values())
    with pytest.raises(ValueError):
        fit_entry([1], [20] * 16)


def test_order():
    data = {(400, 8000): [832] * 16, (800, 8600): [833] * 16, (800, 8400): [831] * 16}
    assert choose(data) == (800, 8400)
    assert choose(dict(reversed(list(data.items())))) == (800, 8400)


@pytest.mark.parametrize("bad", [None, 0, 127, 1537, 4095])
def test_inhibit(bad):
    assert choose({(600, 8400): [832] * 15 + [bad]}) is None


def test_bias_isolation():
    assert choose({FIXED: [128, 1536] * 8}) == FIXED
    sensor = HeaterReadout(CFG)
    for _ in range(4):
        assert not sensor.sample_bias(25, window_valid=False).valid
        assert not sensor.sample(25, 0).valid
    cfg = replace(CFG, noise_rms_v=0.001)
    control = HeaterReadout(cfg, 9)
    samples, info = probe(cfg, POLICY, 9, 25)
    assert info["duration_s"] == pytest.approx(0.162)
    assert all(len(codes) == 16 and None not in codes for codes in samples.values())
    assert samples == probe(cfg, POLICY, 9, 25)[0]
    fresh = HeaterReadout(cfg, 9)
    for _ in range(20):
        assert fresh.sample(25, 1).code == control.sample(25, 1).code
