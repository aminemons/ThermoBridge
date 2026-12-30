"""Synchronous age sideband for the v10 experimental top only."""

import json
import os

from tb.v9_bridge import VariableAgeReadout, bridge


class TaggedBridge(bridge.RTLPlantBridge):
    def __init__(self, dut):
        super().__init__(dut)
        self.case = json.loads(os.environ["THERMO_RTL_CASE_JSON"])
        self.index = 0

    async def next_sample(self, adc_code, max_cycles=20000):
        ages = self.case["ages"]
        missing = self.case["missing"]
        age = ages[self.index % len(ages)]
        if missing and missing[0] <= self.index < missing[1]:
            age = 0
        self.dut.adc_age.value = age
        self.index += 1
        return await super().next_sample(adc_code, max_cycles)


if os.environ.get("THERMO_RTL_PROTOCOL") == "thermobridge-age-v10":
    bridge.HeaterReadout = VariableAgeReadout
    if json.loads(os.environ["THERMO_RTL_READOUT"])["label"] == "adaptive":
        bridge.RTLPlantBridge = TaggedBridge
rtl_ffpi_closed_loop_rc = bridge.rtl_ffpi_closed_loop_rc
