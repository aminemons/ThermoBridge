import json
from pathlib import Path

def protocol(v):
    return json.loads(Path(f"configs/rtl_study_v{v}.json").read_text())

def test_freeze():
    old, new = protocol(5), protocol(6)
    assert new["training"] == []
    assert set(new["arms"]) == {"C1", "C2", "C3", "C4"}
    assert len({x["seed"] for x in new["evaluation"]}) == 40
    for a, b in zip(old["evaluation"], new["evaluation"], strict=True):
        assert b == dict(a, id="v6_" + a["id"], seed=a["seed"] + 10000,
                         initial_setpoint_c=54, step_c=10)
    for k in ("fixed_controller", "heater_supplies_v", "robustness", "engineering_limits"):
        assert old[k] == new[k]

def test_policy():
    p = protocol(6)
    for i, arm in enumerate(p["arms"].values()):
        assert arm == dict(individual=bool(i%2), programmable=i>=2)
    assert p["phase_samples"] == [106,53,79]
    assert p["policy"]["gains"] == [400,600,800]
    assert p["policy"]["references_uv"] == [8000,8400,8600]
    seeds = [x["seed"] for x in p["evaluation"]]
    assert len(set(seeds + [100*s+k for s in seeds for k in [*range(18),*range(20,29)]])) == 40*28
