"""Build the current five-bar candidate and run its MuJoCo scenarios.

    python tools/engineering/robot/simulate.py --out /fresh/candidate [--only stand] [--video]

Use a new output directory outside this checkout. Scenario results stay with the generated model.
"""
from __future__ import annotations

# Support direct-file CLI execution as well as checkout package imports.
if __package__ in (None, ''):
    import sys as _checkout_sys
    from pathlib import Path as _CheckoutPath
    _checkout_sys.path.insert(0, str(_CheckoutPath(__file__).resolve().parents[3]))


import argparse
import json
import os
import sys
import time
from pathlib import Path

R = (Path(__file__).resolve().parents[3])
sys.path.insert(0, str(R))
os.environ.setdefault('MUJOCO_GL', 'egl')

from software.simulation.scenarios import SCENARIOS, recoil_scenario, run          # noqa: E402


def simulate(design: Path | None = None, only=None, video=False, v2=True, out: Path | None = None) -> dict:
    """Run the five-bar model. Reject callers that still request the retired serial leg."""
    if design is not None or not v2:
        raise ValueError('The serial-leg simulator is archived. Use the five-bar model with --out.')
    if out is None:
        raise ValueError('Current five-bar simulation requires a fresh --out outside the source checkout')
    from software.simulation.robot_v2 import build as build_v2, generated_file

    candidate = Path(out).resolve()
    info = build_v2(candidate)
    if info.get('kind') != 'fivebar':
        raise ValueError('Expected a five-bar model candidate')
    xml = generated_file(candidate, info['files']['model'])
    generated_file(candidate, info['files']['rig_manifest'])
    out, exports = candidate / 'scenarios', candidate / 'evidence'
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    suite = dict(SCENARIOS)
    if info.get('head_payload'):
        suite['recoil'] = recoil_scenario(info)
    unknown = set(only or ()) - suite.keys()
    if unknown:
        raise ValueError(f"Unknown scenarios: {', '.join(sorted(unknown))}")
    for name, sc in suite.items():
        if only and name not in only:
            continue
        t0 = time.time()
        res = run(xml, info, sc, video=(out / f'{name}.mp4') if video else None)
        res['wall_s'] = round(time.time() - t0, 2)
        (out / f'{name}.json').write_text(json.dumps(res) + '\n')
        results[name] = {k: v for k, v in res.items() if k not in ('frames', 'link_loads', 'terrain')}
        worst = max(res['motors'].items(), key=lambda kv: kv[1]['of_peak'])
        print(f"  {name:6} {'PASS' if res['pass'] else 'FAIL'}  max lean {res['max_theta_deg']:5.1f}°  "
              f"worst motor {worst[0]} {worst[1]['of_peak'] * 100:4.0f}% of peak  ({res['wall_s']} s)"
              + (f"  — {'; '.join(res['reasons'])}" if res['reasons'] else ''))
    summary = {'kind': info['kind'], 'design': info['design'], 'name': info['name'], 'mass_kg': round(info['total_mass_kg'], 3),
               'mass_reconciles': info['mass_reconciles'], 'scenarios': results,
               'passed': sum(1 for s in results.values() if s['pass']), 'total': len(results), 'estimates': info['estimates'],
               'physical_test': False}
    summary['model_files'] = info['files']
    (out / 'summary.json').write_text(json.dumps(summary, indent=1) + '\n')
    body_evidence(summary, info, exports)
    return summary


def body_evidence(summary, info, exports):
    """exports/body/sim-v2.json: each scenario's verdict, its worst motor and the body's impact, with the model's mass
    and its reconciliation against the body's ledger, the bus voltage and the date: what the body workstream commits."""
    import datetime
    rows = {}
    for n, r in summary['scenarios'].items():
        worst = max(r['motors'].items(), key=lambda kv: kv[1]['of_peak'])
        rows[n] = {'pass': r['pass'], 'reasons': r['reasons'], 'max_theta_deg': r['max_theta_deg'], 'top_speed_mps': r['top_speed_mps'],
                   'worst_motor': [worst[0], worst[1]['peak_torque_nm'], worst[1]['of_peak']], 'saturated_s': max(m['saturated_s'] for m in r['motors'].values()),
                   'body_impact_peak_n': r.get('body_impact_peak_n'), 'fell_at': r.get('fell_at'), 'lqr': r.get('lqr')}
    ev = {'date': datetime.date.today().isoformat(), 'model': 'sim/robot_v2.py (the body as built, D62)', 'mass_kg': summary['mass_kg'],
          'ledger_kg': (info.get('ledger') or {}).get('total_kg'), 'mass_reconciles': summary['mass_reconciles'], 'bus_v': info.get('bus_v'),
          'com_mm': info.get('com_mm'), 'track_mm': info.get('track_mm'), 'passed': summary['passed'], 'total': summary['total'],
          'design_ballast_kg': info.get('design_ballast_kg', 0.0),
          'scenarios': rows, 'model_files': info.get('files'), 'physical_test': False,
          'note': 'Current v2 candidate only; full results/videos are under its fresh scenarios/ directory. Historical rig/results and pad qualification are not replaced.'}
    f = exports / 'body' / ('sim-v2-design-mass.json' if info.get('design_ballast_kg') else 'sim-v2.json')
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(ev, indent=1) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--only', nargs='+', help='Scenario names to run')
    ap.add_argument('--video', action='store_true')
    ap.add_argument('--v2', action='store_true', help=argparse.SUPPRESS)  # compatibility with earlier five-bar callers
    ap.add_argument('--out', required=True, type=Path, help='Fresh five-bar candidate root outside the checkout')
    a = ap.parse_args()
    try:
        summary = simulate(only=a.only, video=a.video, out=a.out)
    except ValueError as exc:
        ap.error(str(exc))
    print(f"  {summary['passed']}/{summary['total']} scenarios pass for the five-bar model ({summary['mass_kg']} kg)")
    return 0 if summary['passed'] == summary['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
