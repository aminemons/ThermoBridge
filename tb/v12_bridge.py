"""Inject signed timestamp errors after acquisition, keeping the age tag independent."""

import json
import os
from tb.v11_bridge import StampedReadout, bridge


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
            self.dut.adc_stamp.value = (
                stamp + self.case["offset_ticks"] * active("bad_stamp")
            ) % 256
            self.dut.stamp_valid.value = int(not active("no_stamp"))
        self.index += 1
        return await super().next_sample(adc_code, max_cycles)


if os.environ.get("THERMO_RTL_PROTOCOL") == "thermobridge-fallback-v12":
    bridge.HeaterReadout = StampedReadout
    bridge.RTLPlantBridge = Delivery
rtl_ffpi_closed_loop_rc = bridge.rtl_ffpi_closed_loop_rc
