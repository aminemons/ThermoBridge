"""Stamp conversions before buffering. Both arms share the same delivery path."""

import json
import os

from tb.v9_bridge import VariableAgeReadout, bridge


class StampedReadout(VariableAgeReadout):
    delivered = None

    def __init__(self, config, seed):
        super().__init__(config, seed)
        self.clock = 128 - config.delay_samples

    def sample(self, temperature_c, duty, *, window_valid=True):
        if not self.config.delay_samples:
            return super().sample(temperature_c, duty, window_valid=window_valid)
        fresh = self.converter.sample(temperature_c, duty, window_valid=window_valid)
        now = self.clock % 256
        self.clock += 1
        self.history.append((now, fresh))
        if len(self.history) < self.history.maxlen:
            return fresh
        age = self.ages[self.index % len(self.ages)]
        self.index += 1
        stamp, reading = self.history[-1 - age]
        StampedReadout.delivered = (now, stamp, reading.code)
        return reading


class Delivery(bridge.RTLPlantBridge):
    def __init__(self, dut):
        super().__init__(dut)
        self.case = json.loads(os.environ["THERMO_RTL_CASE_JSON"])
        self.index = 0

    async def next_sample(self, adc_code, max_cycles=20000):
        now, stamp, code = StampedReadout.delivered
        assert code == adc_code

        def active(key):
            bounds = self.case[key]
            return bool(bounds) and bounds[0] <= self.index < bounds[1]

        tag = self.case["wrong_tag"] or ((now - stamp) % 256)
        self.dut.adc_age.value = 0 if active("missing") else tag
        if hasattr(self.dut, "adc_stamp"):
            self.dut.sample_tick.value = now
            self.dut.adc_stamp.value = (stamp + 8 * active("bad_stamp")) % 256
            self.dut.stamp_valid.value = int(not active("no_stamp"))
        self.index += 1
        return await super().next_sample(adc_code, max_cycles)


if os.environ.get("THERMO_RTL_PROTOCOL") == "thermobridge-timestamp-v11":
    bridge.HeaterReadout = StampedReadout
    bridge.RTLPlantBridge = Delivery
rtl_ffpi_closed_loop_rc = bridge.rtl_ffpi_closed_loop_rc
