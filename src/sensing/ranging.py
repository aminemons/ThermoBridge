"""Factory and ambient observations for the behavioral v6 front end."""

from dataclasses import replace
from itertools import product

from src.sensing.calibration import calibration_coefficients
from src.sensing.readout import HeaterReadout

FIXED = (800, 8600)
BATHS = (45, 70)


def fit_entry(low, high):
    for codes in (low, high):
        if len(codes) != 16 or any(
            type(x) is not int or not 0 < x < 4095 for x in codes
        ):
            raise ValueError("missing, invalid or clipped conversion")
    return calibration_coefficients(round(sum(low) / 16), round(sum(high) / 16), *BATHS)


def configured(config, setting):
    gain, uv = setting
    return replace(config, front_end_gain=gain, front_end_reference_v=uv / 1e6)


def grid(policy):
    return product(policy["gains"], policy["references_uv"])


def characterize(config, policy, seed, programmable=True):
    table = {}
    for i, setting in enumerate(grid(policy)):
        if not programmable and setting != FIXED:
            continue
        entry = table[setting] = {"codes": [], "seeds": []}
        for j, temp in enumerate(BATHS):
            stream = 100 * seed + 2 * i + j
            sensor = HeaterReadout(configured(config, setting), stream)
            entry["seeds"].append(stream)
            for _ in range(config.delay_samples):
                sensor.sample(temp, 1)
            samples = [sensor.sample(temp, 1) for _ in range(policy["count"])]
            entry["codes"].append([s.code if s.valid else None for s in samples])
        try:
            entry["registers"] = list(fit_entry(*entry["codes"]))
        except ValueError as exc:
            entry["reason"] = str(exc)
    return table


def probe(config, policy, seed, ambient):
    samples, streams = {}, []
    for i, setting in enumerate(grid(policy)):
        streams.append(100 * seed + 20 + i)
        sensor = HeaterReadout(configured(config, setting), streams[-1])
        pulses = [
            sensor.sample_bias(ambient, window_valid=True)
            for _ in range(config.delay_samples + policy["count"])
        ]
        samples[setting] = [
            s.code if s.valid else None for s in pulses[config.delay_samples :]
        ]
    duration = len(samples) * len(pulses) * policy["pulse_s"]
    power = config.excitation_v**2 / (
        config.divider_reference_ohm + sensor.resistance(ambient)
    )
    return samples, {
        "streams": streams,
        "duration_s": duration,
        "energy_j": duration * power,
        "discarded_per_setting": config.delay_samples,
        "pulses_per_setting": len(pulses),
    }


def choose(samples):
    eligible = [
        k
        for k, codes in samples.items()
        if len(codes) == 16 and all(type(c) is int and 128 <= c <= 1536 for c in codes)
    ]
    return min(
        eligible,
        key=lambda k: (-k[0], abs(sum(samples[k]) - 16 * 832), k[1]),
        default=None,
    )


def resolve(arm, samples, table):
    setting = choose(samples) if arm["programmable"] else FIXED
    entry = table.get(setting, {})
    registers = entry.get("registers")
    if setting is None:
        status, reason = "no_range", "no eligible startup codes"
    elif registers is None:
        status, reason = "invalid_calibration", entry.get("reason", "missing entry")
    else:
        status, reason = "ready", None
    return {
        "setting": list(setting) if setting else None,
        "registers": registers,
        "status": status,
        "reason": reason,
    }


def startup(device, nominal, case, arm, policy):
    seed = case["seed"]
    table = characterize(
        device if arm["individual"] else nominal, policy, seed, arm["programmable"]
    )
    samples, bias = {}, {"duration_s": 0, "energy_j": 0}
    if arm["programmable"]:
        samples, bias = probe(device, policy, seed, case["ambient_c"])
    return {
        "factory": [dict(setting=list(k), **v) for k, v in table.items()],
        "probes": [{"setting": list(k), "codes": v} for k, v in samples.items()],
        "bias": bias,
        "decision": resolve(arm, samples, table),
        "control_seed": seed,
    }
