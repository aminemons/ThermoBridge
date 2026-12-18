import json
from pathlib import Path


def test_split():
    p = json.loads(Path("configs/rtl_study_v7.json").read_text())
    train, cases = p["training"], p["evaluation"]
    assert len(train) == 12 and len(cases) == 51
    assert {x["seed"] for x in train}.isdisjoint(x["seed"] for x in cases)
    assert len({x["seed"] for x in cases}) == 40
    main = {x["id"]: x for x in cases if "matched" not in x}
    assert len(main) == 40
    for x in cases:
        if "matched" in x:
            assert x == dict(
                main[x["matched"]], id=x["id"], matched=x["matched"], delay_samples=1
            )
            assert main[x["matched"]]["delay_samples"] > 1


def test_training_only():
    from scripts.tune_pi import tune

    p = json.loads(Path("configs/rtl_study_v7.json").read_text())
    p["grid"] = {"kp": [1638, 1024], "ki": [32]}
    result = tune(p)
    assert result == tune({**p, "evaluation": []})
    assert len(result["scores"]) == 2
    assert result["winner"]["kp_q14"] == result["scores"][0]["kp"]
    assert all(len(s["metrics"]) == 24 for s in result["scores"])


def test_changed_duty():
    import pytest

    from scripts.run_rtl_pi import check_duty

    row = {
        "sample_valid": "1",
        "adc_code": "1000",
        "setpoint_c": "53",
        "fault_cause": "0",
        "duty_q8": "255",
    }
    with pytest.raises(ValueError, match="duty"):
        check_duty([row], [26000, 1000], {"kp_q14": 1152, "ki_per_sample_q14": 48})


def test_exclude_control():
    from scripts.run_rtl_pi import summarize_pi

    rows = [
        {
            "mv": 180,
            "arm": a,
            "case": c,
            "matched": match,
            "passed": (a == "tuned" or bool(match)),
            "faults": 0,
        }
        for a in ("baseline", "tuned")
        for c, match in [("primary", None), ("short", "primary")]
    ]
    stats = summarize_pi(rows)["180"]
    assert stats["n"] == stats["wins"] == 1
    assert stats["delay"]["baseline"]["wins"] == 1
