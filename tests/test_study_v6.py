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
        assert b == dict(
            a,
            id="v6_" + a["id"],
            seed=a["seed"] + 10000,
            initial_setpoint_c=54,
            step_c=10,
        )
    for k in (
        "fixed_controller",
        "heater_supplies_v",
        "robustness",
        "engineering_limits",
    ):
        assert old[k] == new[k]


def test_policy():
    p = protocol(6)
    for i, arm in enumerate(p["arms"].values()):
        assert arm == {"individual": bool(i % 2), "programmable": i >= 2}
    assert p["phase_samples"] == [106, 53, 79]
    assert p["policy"]["gains"] == [400, 600, 800]
    assert p["policy"]["references_uv"] == [8000, 8400, 8600]
    seeds = [x["seed"] for x in p["evaluation"]]
    assert (
        len(
            set(
                seeds
                + [100 * s + k for s in seeds for k in [*range(18), *range(20, 29)]]
            )
        )
        == 40 * 28
    )


def test_no_fallback():
    from src.sensing.ranging import resolve

    arm = protocol(6)["arms"]["C4"]
    assert resolve(arm, {}, {})["status"] == "no_range"
    probes = {(800, 8600): [800] * 16, (400, 8000): [800] * 16}
    table = {(400, 8000): {"registers": [26000, 1200]}}
    assert resolve(arm, probes, table)["status"] == "invalid_calibration"


def test_rtl_startup():
    from tempfile import TemporaryDirectory

    from scripts.run_rtl_study import run_trial

    p = protocol(6)
    Path("build").mkdir(exist_ok=True)
    with TemporaryDirectory(dir="build") as directory:
        root = Path(directory)
        for arm, scale, status in [
            ("C4", 1, "ready"),
            ("C3", 0.5, "no_range"),
            ("C2", 0.5, "invalid_calibration"),
            ("C1", 0.9, "ready"),
        ]:
            case = dict(
                p["evaluation"][0], id="fixture", seed=314, heater_r_scale=scale
            )
            frozen = root / "fixture.json"
            frozen.write_text(json.dumps(dict(p, evaluation=[case])))
            m = run_trial(
                case,
                dict(p["fixed_controller"], arm=arm, heater_v=0.15),
                arm,
                frozen,
                root,
            )
            assert m["status"] == status
            if arm == "C4":
                check_tampering(m, root, frozen)
            if status == "ready":
                assert m["sample_count"] == 238
                if scale < 1:
                    assert m["powered_fault_count"] > 0
                    assert m["energy_total_j"] == 0
            else:
                assert m["interlock"] == [[0, 0]] * 32
                assert m["sample_count"] == 0 and m["rmse_hold_c"] is None


def test_complete_matrix():
    import pytest

    from scripts.run_rtl_readout import check_keys, slots

    p = protocol(6)
    keys = slots(p)
    assert len(keys) == len(set(keys)) == 320
    check_keys(keys, p)
    for broken in (keys[:-1], keys[:-1] + keys[:1], keys + keys[:1]):
        with pytest.raises(ValueError):
            check_keys(broken, p)


def test_pairing():
    from scripts.run_rtl_readout import contrast

    a = {"ok": True, "inhibited": False, "lost": True}
    b = {"lost": False, "ok": True, "inhibited": True}
    assert contrast(b, a) == {"wins": 1, "losses": 1, "ties": 1, "n": 3}


def test_denominators():
    from scripts.run_rtl_readout import summarize

    rows = [
        {
            "mv": 150,
            "arm": arm,
            "case": i,
            "profile": i > 0,
            "status": "ready",
            "passed": i > 0,
            "rmse": 1,
            "overshoot": 0,
            "energy_j": 1,
            "sensing_j": 1,
        }
        for arm in protocol(6)["arms"]
        for i in range(3)
    ]
    rows[-1].update(status="no_range", passed=False, rmse=None)
    result = summarize(rows)["150"]
    assert result["C1"]["equal_profile_rate"] == 0.5
    pair = result["C4-C3"]
    assert (pair["n"], pair["cycles"], pair["losses"]) == (3, 2, 1)


def check_tampering(m, root, frozen):
    import pytest

    from scripts.run_rtl_readout import FILES, audit, digest

    run = Path("results/raw/experiments") / m["run_id"]
    log = next(root.glob("C4-*.log"))
    data = {f: (log if f == "simulation.log" else run / f).read_bytes() for f in FILES}
    manifest = json.loads(data["manifest.json"])

    def check(bundle):
        audit(
            ("fixture", 150, "C4"),
            json.loads(frozen.read_text()),
            bundle,
            manifest["source_commit"],
            frozen,
        )

    check(data)
    with pytest.raises(ValueError):
        check({**data, "trace.csv": data["trace.csv"] + b"bad"})
    # Rehashed ADC substitution must fail even when thermal metrics still agree.
    lines = data["trace.csv"].splitlines(keepends=True)
    header = lines[0].decode().strip().split(",")
    cells = lines[1].split(b",")
    cells[header.index("adc_code")] = b"17"
    lines[1] = b",".join(cells)
    trace = b"".join(lines)
    meta = json.loads(data["manifest.json"])
    meta["outputs"][str(run / "trace.csv")] = digest(trace)
    with pytest.raises(ValueError, match="ADC"):
        check({**data, "trace.csv": trace, "manifest.json": json.dumps(meta).encode()})
    for filename, field, value in [
        ("metrics.json", "seed", 8),
        ("metrics.json", "status", "no_range"),
        ("manifest.json", "status", "failed"),
        ("startup.json", "decision", {}),
    ]:
        obj = json.loads(data[filename])
        obj[field] = value
        altered = {**data, filename: json.dumps(obj).encode()}
        if filename != "manifest.json":
            meta = json.loads(data["manifest.json"])
            meta["outputs"][str(run / filename)] = digest(altered[filename])
            altered["manifest.json"] = json.dumps(meta).encode()
        with pytest.raises(ValueError):
            check(altered)
