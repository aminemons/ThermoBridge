import pytest
from src.sensing.ranging import fit_entry
from src.control.fixed_point import calibrate

@pytest.mark.parametrize("a,b", [(0,2000),(1000,4095),(2000,1000),(1000,1000),(1000,1001)])
def test_bad_entry(a,b):
    with pytest.raises(ValueError):
        fit_entry([a]*16, [b]*16)

def test_hidden_rail():
    with pytest.raises(ValueError):
        fit_entry([1000]*15+[0], [2000]*16)

def test_registers():
    g, o = fit_entry([1000]*16, [2000]*16)
    for code, c in [(1000,45),(2000,70)]:
        assert abs(calibrate(code,g,o) - c*64) <= 1

import json
from dataclasses import replace
from pathlib import Path

from src.sensing.ranging import FIXED, characterize
from src.sensing.readout import HeaterReadout, ReadoutConfig
from src.sensing.calibration import calibration_coefficients

POLICY = json.loads(Path("configs/rtl_study_v6.json").read_text())["policy"]
CFG = ReadoutConfig(excitation_v=.018, front_end_gain=800, front_end_reference_v=.0086,
                    delay_samples=2)


def test_factory():
    base = characterize(CFG, POLICY, 1)
    legacy = HeaterReadout(replace(CFG, delay_samples=0))
    assert base[FIXED]["registers"] == list(calibration_coefficients(
        legacy.sample(45, 1).code, legacy.sample(70, 1).code, 45, 70))
    varied = characterize(replace(CFG, r0_ohm=14.4), POLICY, 1)
    assert varied[FIXED]["registers"] != base[FIXED]["registers"]
    assert any("reason" in row for row in varied.values())
    with pytest.raises(ValueError):
        fit_entry([1], [20]*16)

