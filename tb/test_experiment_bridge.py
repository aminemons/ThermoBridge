"""One genuine cocotb RTL -> averaged RC -> divider ADC closed-loop trace."""
from __future__ import annotations

import csv
from dataclasses import replace
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.physics.rc import ThermalRC
from src.sensing import HeaterReadout, ReadoutConfig
from src.sensing.calibration import calibration_coefficients
from tb.rtl_plant_bridge import RTLPlantBridge


@cocotb.test()
async def rtl_ffpi_closed_loop_rc(dut):
    start = datetime.now(timezone.utc)
    run_id = os.environ.get('THERMO_RTL_RUN_ID', "rtl-" + start.strftime("%Y%m%dT%H%M%S%fZ"))
    out = ROOT / "results/raw/experiments" / run_id
    out.mkdir(parents=True, exist_ok=False)
    dut.reset_n.value = 0
    for name in ("adc_valid", "cfg_valid", "cfg_write", "cfg_addr", "cfg_wdata", "adc_code"):
        getattr(dut, name).value = 0
    cocotb.start_soon(Clock(dut.clk, 100, unit="ns").start())
    await Timer(1, unit="us")
    dut.reset_n.value = 1
    await Timer(1, unit="us")

    # Same nominal plant/readout assumptions as the RC reference case. The
    # register calibration is a linear two-point fit to the nonlinear divider.
    evaluation=json.loads((ROOT/"configs/evaluation_v1.json").read_text(encoding="utf-8"))
    base=evaluation["baseline"]; cycle=dict(evaluation["cycle"]); dt=evaluation["time_step_s"]
    training=os.environ.get('THERMO_RTL_TRAINING')=='1'
    if training: cycle['initial_setpoint_c']=50.0
    case=json.loads(os.environ.get('THERMO_RTL_CASE_JSON','{}'))
    for key in ('initial_setpoint_c','step_c'):
        if key in case:cycle[key]=case[key]
    robustness = json.loads(os.environ.get('THERMO_RTL_ROBUSTNESS', 'null'))
    nominal = base
    base = dict(nominal, ambient_c=case.get('ambient_c', nominal['ambient_c']))
    if robustness is not None:
        for parameter, scale in (
            ('r_th_k_per_w', 'rth_scale'), ('c_th_j_per_k', 'cth_scale'),
            ('heater_r_ohm', 'heater_r_scale'), ('r_tcr_per_k', 'tcr_scale'),
        ):
            base[parameter] *= case[scale]
    base['heater_v'] = float(os.environ.get('THERMO_RTL_HEATER_V',base['heater_v']))
    plant = ThermalRC(r_th_k_per_w=base["r_th_k_per_w"],c_th_j_per_k=base["c_th_j_per_k"],ambient_c=base["ambient_c"],heater_v=base["heater_v"],heater_r_ohm=base["heater_r_ohm"],r_tcr_per_k=base["r_tcr_per_k"])
    # Explicit ideal differential front end centers the divider output before
    # amplification. It is external behavioural circuitry, not an on-chip OTA.
    readout = HeaterReadout(ReadoutConfig(r0_ohm=base["heater_r_ohm"],tcr_per_k=base["r_tcr_per_k"],reference_c=25.0,calibration_r0_ohm=base["heater_r_ohm"],calibration_tcr_per_k=base["r_tcr_per_k"],divider_reference_ohm=base["heater_r_ohm"],excitation_v=0.018,front_end_gain=800.0,front_end_reference_v=0.0086,adc_reference_v=1.8,valid_temperature_c=(20,350),delay_samples=0,noise_rms_v=0), seed=11)
    readout=HeaterReadout(replace(readout.config,noise_rms_v=case.get('noise_rms_v',0)),seed=case.get('seed',11))
    calibration = HeaterReadout(replace(
        readout.config, r0_ohm=nominal['heater_r_ohm'], tcr_per_k=nominal['r_tcr_per_k'],
        divider_reference_ohm=nominal['heater_r_ohm'], noise_rms_v=0,
    ), seed=0)
    if robustness is not None:
        readout = HeaterReadout(replace(
            readout.config, calibration_r0_ohm=nominal['heater_r_ohm'],
            calibration_tcr_per_k=nominal['r_tcr_per_k'],
            divider_reference_ohm=nominal['heater_r_ohm'],
            delay_samples=case['delay_samples'], gain_error_fraction=case['gain_error'],
            offset_error_v=case['offset_v'],
        ), seed=case['seed'])
    calibration_c = json.loads(os.environ.get('THERMO_RTL_CALIBRATION_C', '[40,80]'))
    lo_code = calibration.sample(calibration_c[0], 1.0).code
    hi_code = calibration.sample(calibration_c[1], 1.0).code
    gain_q14, offset_q6 = calibration_coefficients(
        lo_code, hi_code, calibration_c[0], calibration_c[1]
    )
    mode = json.loads(os.environ.get("THERMO_RTL_READOUT", "null"))
    if mode:
        from src.sensing.ranging import configured, startup
        record = startup(readout.config, calibration.config, case, mode["arm"], mode["policy"])
        (out/"startup.json").write_text(json.dumps(record, allow_nan=False))
        choice = record["decision"]
        common = dict(arm=mode["label"], status=choice["status"], seed=case["seed"],
                      run_id=run_id, scenario_id=case["id"], heater_voltage_v=base["heater_v"])
        if choice["status"] != "ready":
            observations = []
            for _ in range(32):
                await Timer(100, unit="ns")
                observations.append([int(dut.duty_q8.value), int(dut.pwm_out.value)])
                assert observations[-1] == [0, 0]
            (out/"trace.csv").write_text("t_s,phase,duty_q8,heater_power_w\n")
            (out/"metrics.json").write_text(json.dumps(dict(
                **common, interlock=observations, sample_count=0, energy_total_j=0,
                rmse_hold_c=None, overshoot_hold_c=None, settling_time_after_step_s=None,
                powered_fault_count=0)))
            return
        gain_q14, offset_q6 = choice["registers"]
        readout = HeaterReadout(configured(readout.config, choice["setting"]), case["seed"])
    bridge = RTLPlantBridge(dut)
    await bridge.write(bridge.REG_CTRL, 5)  # enable + lookup feedforward
    await bridge.write(bridge.REG_SETPOINT, round(cycle["initial_setpoint_c"] * 64))
    await bridge.write(bridge.REG_CAL_OFFSET, offset_q6)
    await bridge.write(bridge.REG_ADC_GAIN, gain_q14)
    # Gains selected in the separate training-only Python campaign. Ki is
    # scaled by dt because RTL integrates once per accepted control sample.
    if mode:
        kp_q14 = int(os.environ["THERMO_RTL_KP_Q14"])
        ki_q14 = int(os.environ["THERMO_RTL_KI_Q14"])
    else:
        tuning_paths=sorted((ROOT/"results/raw/experiments").glob("exp-*/training_tuning.json"))
        if not tuning_paths:
            raise RuntimeError("run the paired Python reference campaign first to select gains on training only")
        selected=json.loads(tuning_paths[-1].read_text(encoding="utf-8"))["selected"]["ffpi"]
        chosen=ROOT/'configs/rtl_tuned.json'
        quantized=json.loads(chosen.read_text()) if chosen.exists() else {}
        kp_q14=int(os.environ.get('THERMO_RTL_KP_Q14',quantized.get('kp_q14',round(selected['kp']*(1<<14)))))
        ki_q14=int(os.environ.get('THERMO_RTL_KI_Q14',quantized.get('ki_per_sample_q14',round(selected['ki']*dt*(1<<14)))))
    kp,ki=kp_q14/(1<<14),ki_q14/(1<<14)/dt
    await bridge.write(bridge.REG_KP, kp_q14)
    await bridge.write(bridge.REG_KI, ki_q14)
    await bridge.write(bridge.REG_LIMIT, 110 * 64)
    await bridge.write(bridge.REG_OUT_MIN, 0)
    await bridge.write(bridge.REG_OUT_MAX, 256)
    lut=json.loads((ROOT/"configs/feedforward_lut.json").read_text(encoding="utf-8"))["bins"]
    for index,entry in enumerate(lut):
        await bridge.write(0x40+4*index,entry["duty_q8"])
    await bridge.commit()

    cycle_tau_s = (nominal['r_th_k_per_w'] * nominal['c_th_j_per_k']
                   if robustness is not None else plant.tau_s)
    nw, nh, nc = (round(cycle[key] * cycle_tau_s / dt)
                  for key in ('warmup_tau', 'hold_tau', 'cool_tau'))
    step_i, cool_i, total = nw+round(nh*cycle["step_at_hold_fraction"]), nw+nh, nw+nh+nc
    temp = plant.ambient_c
    applied = 1 / 256
    # Fill the delay line at the initial ambient equilibrium before starting the cycle.
    for _ in range(readout.config.delay_samples + 1):
        sample = readout.sample(temp, applied)
    assert sample.valid
    latest_code = sample.code
    trace=[]; energy={"warmup":0.0,"hold":0.0,"cooldown":0.0}; sensing_energy=0.0
    powered_fault_latched = False
    for i in range(total):
        phase="warmup" if i<nw else "hold" if i<cool_i else "cooldown"
        target=cycle["initial_setpoint_c"]+(cycle["step_c"] if i>=step_i else 0)
        if i == step_i:
            await bridge.write(bridge.REG_SETPOINT,round((cycle["initial_setpoint_c"]+cycle["step_c"])*64))
            await bridge.commit(max_cycles=300)
        if i == cool_i:
            await bridge.write(bridge.REG_CTRL, 0)
            await bridge.commit(max_cycles=300)
        if phase == "cooldown" or powered_fault_latched:
            dut.adc_valid.value = 0
            await Timer(3200, unit="ns")
            result={"duty_q8":int(dut.duty_q8.value),"fault_cause":int(dut.fault_cause.value)}
            assert int(dut.pwm_out.value) == 0
        else:
            result=await bridge.next_sample(latest_code,max_cycles=300)
        if phase == "cooldown":
            assert result["duty_q8"] == 0
            if robustness is None:
                assert result["fault_cause"] in (0, 4)
        elif robustness is None:
            assert result["fault_cause"] == 0, f"RTL fault latched at interval {i}: {result}"
        elif result["fault_cause"]:
            powered_fault_latched = True
            assert int(dut.pwm_out.value) == 0
        if mode:
            assert int(dut.active_adc_gain.value) == gain_q14
            assert dut.active_cal_offset.value.to_signed() == offset_q6
        previous_q8 = result["duty_q8"]
        powered = phase != "cooldown" and not powered_fault_latched
        applied = max(previous_q8, 1) / 256.0 if powered else 0.0
        power=plant.power(applied,temp)
        energy[phase]+=power*dt
        trace.append({"t_s":i*dt,"temp_c":temp,"setpoint_c":target,"duty_q8":previous_q8,"applied_duty_including_measurement_pulse":applied,"heater_power_w":power,"sample_valid":int(phase!="cooldown"),"phase":phase,"fault_cause":result["fault_cause"],"estimated_temp_c":result.get('temp_q6',float('nan'))/64})
        temp = plant.step(temp, applied, dt)
        sample = readout.sample(temp, applied)
        if robustness is None:
            assert sample.valid == (phase != "cooldown")
            sensing_energy += sample.sense_power_w * dt
        else:
            observable = applied >= readout.config.window_min_duty
            sense_power = (readout.config.excitation_v**2 /
                           (readout.config.divider_reference_ohm + readout.resistance(temp))
                           if observable else 0.0)
            sensing_energy += sense_power * dt
            trace[-1].update(
                adc_code=result.get('adc_code', ''), sample_valid=int('adc_code' in result),
                sensing_power_w=sense_power, post_step=int(step_i <= i < cool_i),
            )
        if sample.valid:
            latest_code = sample.code

    trace_path=out/"trace.csv"
    with trace_path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(trace[0])); w.writeheader(); w.writerows(trace)
    hold=trace[nw:cool_i]
    errors=[x["temp_c"]-x["setpoint_c"] for x in hold]
    summary={"run_id":run_id,"simulation_kind":"rtl_in_loop_cocotb_icarus","plant":"primary fitted RC ROM from spatial FVM; duty read from RTL at every sample; nonlinear divider ADC feeds next sample","arithmetic":"synthesizable RTL controller; Q14 KP/KI, Q6 calibration/setpoint, Q8 duty","paired_reference":"Python reference RC run in experiment metrics CSV; this accelerated trace is a separate subset","scenario_id":"E01_nominal","seed":11,"controller":"thermobridge_top feedforward plus PI with frozen spatial-FVM LUT","kp":kp,"ki_per_s":ki,"control_dt_s":dt,"control_div_clock_cycles":32,"rmse_hold_c":math.sqrt(sum(e*e for e in errors)/len(errors)),"energy_warmup_j":energy["warmup"],"energy_hold_j":energy["hold"],"energy_cooldown_j":energy["cooldown"],"energy_total_j":sum(energy.values()),"sensing_energy_j":sensing_energy,"sample_count":len(trace),"fault_count":0}
    summary.pop('fault_count')
    summary.update(training_only=training,scenario_id='train_50_to_60' if training else 'E01_nominal',kp_q14=kp_q14,ki_per_sample_q14=ki_q14,
        powered_fault_count=sum(bool(x['fault_cause']) for x in trace if x['phase']!='cooldown'),
        cooldown_stale_latched=any(x['fault_cause']==4 for x in trace if x['phase']=='cooldown'),
        paired_reference='Separate RTL subset with explicitly centered ideal external readout; not identical to Python front end',
        readout={'gain':800,'reference_v':.0086,'excitation_v':.018,'calibration_c':calibration_c,'amplifier_power':'not modeled'})
    if case:
        summary.update(scenario_id=case['id'],seed=case['seed'],case=case,
            protocol=os.environ.get('THERMO_RTL_PROTOCOL','thermobridge-rtl-retuning-v2'),previously_observed=case.get('previously_observed',False))
    summary['overshoot_hold_c']=max(0.0,max(errors))
    summary['heater_voltage_v'] = base['heater_v']
    summary['readout_rmse_hold_c']=math.sqrt(sum((r['estimated_temp_c']-r['temp_c'])**2 for r in hold)/len(hold))
    if robustness is not None:
        dwell = robustness['settling_dwell_samples']
        settle_index = next((
            i for i in range(step_i, cool_i - dwell + 1)
            if all(abs(row['temp_c'] - row['setpoint_c']) <= robustness['settling_band_c']
                   for row in trace[i:i + dwell])
        ), None)
        summary.update(
            settling_time_after_step_s=None if settle_index is None else (settle_index - step_i) * dt,
            peak_temperature_c=max(row['temp_c'] for row in trace),
            applied_plant={key: base[key] for key in (
                'r_th_k_per_w', 'c_th_j_per_k', 'heater_r_ohm', 'r_tcr_per_k', 'ambient_c'
            )},
        )
        readout_errors = [
            row['estimated_temp_c'] - row['temp_c']
            for row in hold if row['sample_valid']
        ]
        summary['readout_rmse_hold_c'] = (
            math.sqrt(sum(error * error for error in readout_errors) / len(readout_errors))
            if readout_errors else None
        )
        summary['readout_hold_sample_count'] = len(readout_errors)
        summary['readout'].update(
            delay_samples=readout.config.delay_samples, gain_error=readout.config.gain_error_fraction,
            offset_v=readout.config.offset_error_v, noise_rms_v=readout.config.noise_rms_v,
            calibration_gain_q14=gain_q14, calibration_offset_q6=offset_q6,
        )
    if mode:
        summary.update(common)
        summary["readout"].update(gain=readout.config.front_end_gain,
                                  reference_v=readout.config.front_end_reference_v)
    (out/"metrics.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    dut._log.info("RTL-in-loop experiment complete: %s",json.dumps(summary))
