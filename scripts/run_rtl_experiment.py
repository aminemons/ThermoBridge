"""Run a dedicated cocotb loop; accept only this invocation's verified output."""
import argparse
import json
import os
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from cocotb_tools.runner import get_runner

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_manifest import write_manifest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--case');parser.add_argument('--kp-q14',type=int);parser.add_argument('--ki-q14',type=int)
    parser.add_argument('--protocol', type=Path, default=ROOT/'configs/rtl_study_v2.json')
    parser.add_argument('--calibration-c', type=float, nargs=2, metavar=('LOW', 'HIGH'))
    parser.add_argument('--heater-v', type=float)
    parser.add_argument("--arm", choices=("C1","C2","C3","C4","baseline","tuned","predictor","adaptive","timestamp","fixed"))
    args=parser.parse_args();started=datetime.now(UTC)
    run_prefix = 'rtl-'
    extra={'PYTHONPATH':str(ROOT)+os.pathsep+str(ROOT/'tb')}
    inputs=[ROOT/p for p in ['rtl/thermobridge_top.sv','tb/test_experiment_bridge.py','tb/rtl_plant_bridge.py','src/physics/rc.py','src/sensing/readout.py','src/sensing/calibration.py','configs/evaluation_v1.json','configs/feedforward_lut.json','configs/rtl_tuned.json','scripts/run_rtl_experiment.py']]
    if args.case:
        path=args.protocol.resolve();protocol=json.loads(path.read_text());inputs.append(path)
        cases=protocol['training']+protocol['evaluation']
        case=next((c for c in cases if c['id']==args.case),None)
        if case is None:parser.error('unknown frozen study case')
        extra.update(THERMO_RTL_CASE_JSON=json.dumps(case),THERMO_RTL_TRAINING=str(int(case in protocol['training'])))
        extra['THERMO_RTL_PROTOCOL'] = protocol['protocol']
        if 'robustness' in protocol:
            extra['THERMO_RTL_ROBUSTNESS'] = json.dumps(protocol['robustness'])
        suffix = protocol['protocol'].rsplit('-', 1)[-1]
        run_prefix = {'v3':'rtl3-', 'v4':'rtl4-', 'v5':'rtl5-'}.get(suffix, 'rtl2-')
    extra['THERMO_RTL_READOUT'] = 'null'
    if args.case and protocol['protocol'] in ('thermobridge-readout-v6','thermobridge-pi-v7','thermobridge-predictor-v8','thermobridge-robustness-v9','thermobridge-age-v10','thermobridge-timestamp-v11','thermobridge-fallback-v12'):
        fixed = protocol['fixed_controller']
        if suffix in ('v8','v9','v10','v11','v12'):
            from scripts.run_manifest import sha256_file
            from scripts.run_rtl_predictor import DIGEST, variant
            if suffix == 'v9':
                from scripts.run_v9 import DIGEST
                inputs.extend([ROOT/'tb/v9_bridge.py', ROOT/'scripts/run_v9.py', ROOT/'src/control/fixed_point.py'])
            if suffix in ('v10','v11','v12'):
                from scripts.run_v10 import DIGEST
                from scripts.run_v10 import variant as age_variant
                inputs.extend([ROOT/f for f in ('tb/v9_bridge.py','tb/v10_bridge.py','scripts/run_v10.py',
                    'src/control/fixed_point.py','rtl/age_selector.sv','rtl/v10_feedback.svh')])
            if suffix in ('v11','v12'):
                from scripts.run_v11 import DIGEST
                from scripts.run_v11 import variant as time_variant
                inputs.extend([ROOT/f for f in ('scripts/run_v11.py','tb/v11_bridge.py',
                    'rtl/time_predictor.sv','rtl/v11_feedback.svh')])
            if suffix == 'v12':
                from scripts.run_v12 import DIGEST, predictor
                inputs.extend([ROOT/'scripts/run_v12.py', ROOT/'tb/v12_bridge.py'])
            if sha256_file(path)!=DIGEST:
                parser.error("modified predictor protocol")
            inputs.extend([ROOT/'scripts/run_rtl_predictor.py', ROOT/'src/control/predictor.py',
                           ROOT/'rtl/v8_feedback.svh', ROOT/'rtl/delay_predictor.sv'])
        if suffix == 'v7':
            from scripts.run_manifest import sha256_file
            from scripts.tune_pi import DIGEST, LOCK, controller
            if sha256_file(path)!=DIGEST or case in protocol['training']:
                parser.error("v7 requires a frozen evaluation case")
            fixed = controller(protocol, args.arm)
            inputs.extend([LOCK, ROOT/'scripts/tune_pi.py', ROOT/'src/control/fixed_point.py'])
        if (args.arm not in protocol['arms'] or args.heater_v not in protocol['heater_supplies_v']
                or args.kp_q14 != fixed['kp_q14'] or args.ki_q14 != fixed['ki_per_sample_q14']
                or args.calibration_c != fixed['calibration_c']):
            parser.error("study needs a frozen arm, supply and controller")
        run_prefix = 'rtl'+suffix[1:]+'-'
        extra['THERMO_RTL_READOUT'] = json.dumps({
            'label': args.arm, 'arm': protocol['arms'][args.arm], 'policy': protocol['policy']})
        inputs.extend([ROOT/'src/sensing/ranging.py', ROOT/'scripts/run_rtl_study.py'])
    elif args.arm:
        parser.error("--arm requires a readout protocol")
    if args.calibration_c is not None:
        low, high = args.calibration_c
        if not 20 <= low < high <= 350:
            parser.error('Calibration bounds must increase within 20 to 350 C')
        extra['THERMO_RTL_CALIBRATION_C'] = json.dumps(args.calibration_c)
    if args.heater_v is not None:
        if not 0 < args.heater_v <= 1.8:
            parser.error('External heater voltage must be positive and at most 1.8 V')
        extra['THERMO_RTL_HEATER_V'] = str(args.heater_v)
    run_id = run_prefix + started.strftime('%Y%m%dT%H%M%S%fZ')
    if run_prefix in ("rtl11-", "rtl12-"):
        run_id += f"-{os.getpid()}"
    extra['THERMO_RTL_RUN_ID'] = run_id
    for name,value in [('THERMO_RTL_KP_Q14',args.kp_q14),('THERMO_RTL_KI_Q14',args.ki_q14)]:
        if value is not None:extra[name]=str(value)
    runner=get_runner('icarus');build=ROOT/'build/rtl-experiment'/run_id
    sources = [ROOT/'rtl/thermobridge_top.sv']
    if args.arm == "predictor":
        sources = [ROOT/'rtl/delay_predictor.sv', variant(build,case.get('programmed', case['delay_samples']))]
        inputs.append(sources[-1])
    if args.arm == "adaptive":
        sources = [ROOT/'rtl/delay_predictor.sv', ROOT/'rtl/age_selector.sv', age_variant(build)]
        inputs.append(sources[-1])
    if args.arm == "timestamp":
        sources = [ROOT/'rtl/age_selector.sv',ROOT/'rtl/time_predictor.sv',time_variant(build)]
        inputs.append(sources[-1])
    if args.arm == "fixed":
        sources = [ROOT/'rtl/age_selector.sv', predictor(build), time_variant(build)]
        inputs.extend(sources[1:])
    runner.build(sources=sources,hdl_toplevel='thermobridge_top',build_dir=build,parameters={'CONTROL_DIV':32},always=True)
    module = 'tb.v9_bridge' if run_prefix == 'rtl9-' else 'tb.test_experiment_bridge'
    if run_prefix == 'rtl10-':
        module = 'tb.v10_bridge'
    if run_prefix == 'rtl11-':
        module = 'tb.v11_bridge'
    if run_prefix == 'rtl12-':
        module = 'tb.v12_bridge'
    result_xml = runner.test(hdl_toplevel='thermobridge_top',test_module=module,test_dir=build,build_dir=build,extra_env=extra)
    xml=ET.parse(result_xml).getroot()
    if not xml.findall('.//testcase') or xml.findall('.//failure') or xml.findall('.//error'):
        raise SystemExit('RTL-in-loop failed; no successful manifest was written.')
    out=ROOT/'results/raw/experiments'/run_id
    if not all((out/name).is_file() for name in ['trace.csv','metrics.json']):
        raise SystemExit('This invocation did not produce required experiment outputs.')
    if args.arm in ("predictor","adaptive","timestamp","fixed"):
        metrics = json.loads((out/'metrics.json').read_text())
        if args.arm in ("adaptive","timestamp","fixed"):
            samples = [list(map(int,line.split())) for line in (build/'age_feedback.txt').read_text().splitlines()]
            metrics['age_log'] = [s[:-1] for s in samples]
            metrics['feedback_q6'] = [s[-1] for s in samples]
        else:
            metrics['feedback_q6'] = [int(v) for v in (build/'v8_feedback.txt').read_text().splitlines()]
        (out/'metrics.json').write_text(json.dumps(metrics,allow_nan=False,indent=2)+'\n')
    log=out/'run.log';log.write_text('Icarus/cocotb passed. RTL duty drives the RC plant; nonlinear ADC supplies feedback. CONTROL_DIV=32 accelerates the declared 1 ms plant interval.\n')
    write_manifest(out/'manifest.json',run_id=run_id,command=[sys.executable,'scripts/run_rtl_experiment.py',*sys.argv[1:]],input_paths=inputs,seed=json.loads((out/'metrics.json').read_text())['seed'],started=started,status='complete',output_paths=[out/'trace.csv',out/'metrics.json',log]+([out/'startup.json'] if args.arm else []),extra={
        'simulation_kind':'Actual RTL-in-loop; accelerated control divider32',
        'tool_versions': {
            'python': platform.python_version(),
            'cocotb': version('cocotb'),
            'iverilog': subprocess.check_output(['iverilog', '-V'], stderr=subprocess.DEVNULL, text=True).splitlines()[0],
        },
    })
    print('RTL-in-loop trace saved: '+str(out))
if __name__=='__main__':main()
