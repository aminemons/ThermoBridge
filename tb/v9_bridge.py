"""V9-only cocotb entry point. Each simulator process owns one ADC stream."""

import json
import os
from collections import deque
from dataclasses import replace

from src.sensing import HeaterReadout
from tb import test_experiment_bridge as bridge


class VariableAgeReadout(HeaterReadout):
    """Select an already converted sample, including its original noise."""

    def __init__(self, config, seed):
        super().__init__(config, seed)
        self.ages = json.loads(os.environ["THERMO_RTL_CASE_JSON"])["ages"]
        self.history = deque(maxlen=config.delay_samples + 1)
        self.converter = HeaterReadout(replace(config, delay_samples=0), seed)
        self.index = 0

    def sample(self, temperature_c, duty, *, window_valid=True):
        if not self.config.delay_samples:
            return super().sample(temperature_c, duty, window_valid=window_valid)
        fresh = self.converter.sample(temperature_c, duty, window_valid=window_valid)
        self.history.append(fresh)
        if len(self.history) < self.history.maxlen:
            return replace(fresh, valid=False)
        age = self.ages[self.index % len(self.ages)]
        self.index += 1
        return self.history[-1 - age]


# Keep the archived bridge and factory calibration unchanged on disk.
if os.environ.get("THERMO_RTL_PROTOCOL") == "thermobridge-robustness-v9":
    bridge.HeaterReadout = VariableAgeReadout
rtl_ffpi_closed_loop_rc = bridge.rtl_ffpi_closed_loop_rc
