import json

import pytest
from test_v11 import simulate, vectors

from scripts.run_manifest import sha256_file
from scripts.run_rtl_readout import slots
from scripts.run_v11 import PROTOCOL as PRIOR
from scripts.run_v11 import TimeModel, variant
from scripts.run_v12 import DIGEST, PROTOCOL, predictor, verify_controls


def test_protocol():
    p = json.loads(PROTOCOL.read_text())
    old = json.loads(PRIOR.read_text())
    assert sha256_file(PROTOCOL) == DIGEST
    assert len(slots(p)) == len(set(slots(p))) == 1976
    for key in (
        "training",
        "fixed_controller",
        "policy",
        "primary_mv",
        "minimum_percent",
        "engineering_limits",
    ):
        assert p[key] == old[key]
    assert p["arms"]["fixed"] == p["arms"]["timestamp"] == old["arms"]["timestamp"]
    for case in p["evaluation"]:
        assert case["seed"] == 72000 + int(case["id"][1:3])
        if case["timing"].startswith("false_"):
            assert case["bad_stamp"] == [0, 159] and not case["wrong_tag"]
            assert {
                case["delay_samples"],
                case["delay_samples"] - case["offset_ticks"],
            } == {2, 3}


def test_fixed(tmp_path):
    model = TimeModel()
    model.fixed = True
    vectors(tmp_path, model, predictor(tmp_path))
    simulate(
        tmp_path,
        "fault_bench",
        variant(tmp_path),
        "tb/predictor_faults.sv",
        predictor=predictor(tmp_path),
    )


def test_only_blind_mode_changes():
    for fixed, expected in [(False, 290), (True, 280)]:
        model = TimeModel()
        model.fixed = fixed
        for tag in [3, 3, 3, 0, 0, 0, 0]:
            model.update(200, 100, True, tag, 0, 0, False, 100)
        assert model.update(240, 100, True, 0, 0, 0, False, 120) == (0, 0, expected)
    controls = {}
    row = {"profile": "E01", "mv": 180, "timing": "false_two", "arm": "timestamp"}
    verify_controls(row, b"first", controls)
    with pytest.raises(ValueError, match="paired timing"):
        verify_controls(dict(row, arm="fixed"), b"second", controls)


@pytest.mark.parametrize(
    ("blind", "reported"), [("blind2", "two"), ("blind3", "false_three")]
)
def test_blind_equivalence(blind, reported):
    row = {"profile": "E01", "mv": 180, "timing": reported, "arm": "timestamp"}
    controls = {}
    verify_controls(row, b"reported", controls)
    verify_controls(dict(row, timing=blind), b"blend", controls)
    with pytest.raises(ValueError, match="paired timing"):
        verify_controls(dict(row, arm="fixed", timing=blind), b"mismatch", controls)


def test_adoption_threshold():
    from scripts.run_v12 import summary

    rows = [
        {
            "case": i,
            "mv": 180,
            "profile": "E01_nominal",
            "timing": "one" if i == 0 else "blind3",
            "arm": arm,
            "faults": 0,
            "passed": arm == "timestamp" or i < 704,
        }
        for i in range(741)
        for arm in ("timestamp", "fixed")
    ]
    assert summary(rows)["matrix_pass"]
    rows[2 * 703 + 1]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[-1]["passed"] = rows[-3]["passed"] = True
    rows[1]["passed"] = False
    assert not summary(rows)["matrix_pass"]
    rows[1]["passed"] = True
    rows[-1]["faults"] = 1
    assert not summary(rows)["matrix_pass"]
