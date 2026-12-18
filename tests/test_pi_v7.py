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
