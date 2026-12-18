import json
from pathlib import Path


def test_frozen():
    p=json.loads(Path("configs/rtl_study_v8.json").read_text())
    old=json.loads(Path("configs/rtl_study_v7.json").read_text())
    assert p["fixed_controller"]==json.loads(Path("configs/rtl_pi_v7.json").read_text())["controller"]
    assert not p["training"] and len(p["evaluation"])==51
    assert set(p["arms"])=={"baseline","predictor"}
    assert p["arms"]["predictor"]==p["arms"]["baseline"]==old["arms"]["tuned"]
    for x,y in zip(p["evaluation"],old["evaluation"],strict=True):
        expected=dict(y,seed=y["seed"]+10000,id="p_"+y["id"],initial_setpoint_c=53.5)
        if "matched" in y:
            expected["matched"]="p_"+y["matched"]
        assert x==expected
