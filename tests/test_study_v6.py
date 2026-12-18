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
def test_no_fallback():
    from src.sensing.ranging import resolve
    arm = protocol(6)["arms"]["C4"]
    assert resolve(arm, {}, {})["status"] == "no_range"
    probes = {(800,8600):[800]*16,(400,8000):[800]*16}
    table = {(400,8000): {"registers": [26000,1200]}}
    assert resolve(arm, probes, table)["status"] == "invalid_calibration"


def test_rtl_startup():
    from tempfile import TemporaryDirectory
    from scripts.run_rtl_study import run_trial
    p = protocol(6)
    Path("build").mkdir(exist_ok=True)
    with TemporaryDirectory(dir="build") as directory:
        root = Path(directory)
        for arm, scale, status in [("C4",1,"ready"), ("C3",.5,"no_range"),
                                   ("C2",.5,"invalid_calibration"), ("C1",.9,"ready")]:
            case = dict(p["evaluation"][0], id="fixture", seed=314, heater_r_scale=scale)
            frozen = root / "fixture.json"
            frozen.write_text(json.dumps(dict(p, evaluation=[case])))
            m = run_trial(case, dict(p["fixed_controller"], arm=arm, heater_v=.15),
                          arm, frozen, root)
            assert m["status"] == status
            if status == "ready":
                assert m["sample_count"] == 238
                if scale < 1:
                    assert m["powered_fault_count"] > 0
                    assert m["energy_total_j"] == 0
            else:
                assert m["interlock"] == [[0,0]]*32
                assert m["sample_count"] == 0 and m["rmse_hold_c"] is None
