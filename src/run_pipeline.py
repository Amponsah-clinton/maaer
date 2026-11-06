"""One-command end-to-end pipeline for the independently reconstructed model.

Full local PASS means only model/code/figure reproduction; original-author CAFARA
replication and independently installed SeQUeNCe are separate, non-faked gates.

Examples:
  bash run_all.sh
  bash run_all.sh --smoke
  bash run_all.sh --require-external --upstream /some/repo --lookup /some/data.csv
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def execute(stage,argv,results,timeout_s=None):
    started=time.monotonic()
    print(f'\n===== {stage.upper()} =====',flush=True)
    path=ROOT/'validation'/'logs'/f'{stage}.log'
    path.parent.mkdir(parents=True,exist_ok=True)
    status='FAIL'; result_code=1
    with path.open('w',encoding='utf-8') as f:
        p=subprocess.Popen(argv,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,env={**os.environ,'MPLBACKEND':'Agg'})
        try:
            # Iterate to provide progress messages as they arrive. No deadlocks;
            # child timeouts are enforced externally for long-running commands.
            for line in p.stdout:
                f.write(line); f.flush();print(line,end='',flush=True)
            result_code=p.wait(timeout=timeout_s)
            status='PASS' if result_code==0 else 'FAIL'
        except subprocess.TimeoutExpired:
            p.kill();p.wait();status='TIMEOUT';result_code=124
            f.write('Process timed out and was terminated.\n')
    results[stage]={'status':status,'exit_code':result_code,'elapsed_s':round(time.monotonic()-started,3),'log':str(path.relative_to(ROOT))}
    if status!='PASS':raise RuntimeError(f'{stage} failed ({status}, exit={result_code}). See {path}')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--smoke',action='store_true',help='small quick smoke run, stored in validation/smoke_data and smoke_figures, does not overwrite full outputs')
    ap.add_argument('--require-external',action='store_true',help='fail unless BOTH upstream and SeQUeNCe extra gates really execute and pass; there is no offline bypass')
    ap.add_argument('--upstream',type=Path,default=None,help='path to ORIGINAL CAFARA repository, required for upstream integration')
    ap.add_argument('--lookup',type=Path,default=None,help='original authors CSV lookup (not synthetic)')
    ap.add_argument('--out',type=Path,default=None,help='optional output data dir, default results/data')
    args=ap.parse_args()
    start=time.monotonic();results={}
    data=(args.out or (Path('validation/smoke_data') if args.smoke else Path('results/data')))
    fig=Path('validation/smoke_figures') if args.smoke else Path('results/figures')
    data=Path(data);fig=Path(fig)
    if not data.is_absolute():data=ROOT/data
    if not fig.is_absolute():fig=ROOT/fig
    py=sys.executable
    try:
        execute('main_simulation',[py,'src/matched_event_model.py','--seeds',str(2 if args.smoke else 10),'--requests',str(8 if args.smoke else 80),'--forecast',str(8 if args.smoke else 24),'--out',str(data)],results)
        if not args.smoke:
            execute('load_sweep',[py,'src/run_load_sweep.py','--out',str(data/'load_sweep.csv')],results)
        execute('numeric_audit',[py,'src/audit_matched_results.py','--data',str(data),'--out',str(ROOT/'validation'/('smoke_numeric_audit.json' if args.smoke else 'numeric_audit.json'))],results)
        execute('independent_density_oracle',[py,'src/independent_density_oracle.py'],results)
        execute('pytest',[py,'-m','pytest','-q','tests'],results)
        # plotting: smoke mode has too few network seeds or no sweep for
        # scientifically meaningful figures, so use main data for figures.
        if not args.smoke:
            execute('figures',[py,'src/plot_matched_results.py','--data',str(data),'--output',str(fig)],results)
            execute('output_integrity',[py,'src/check_output_integrity.py','--data',str(data),'--figures',str(fig)],results)
        execute('external_gates',[py,'src/external_gates.py',*(['--upstream',str(args.upstream)] if args.upstream else []),*(['--lookup',str(args.lookup)] if args.lookup else [])],results)
        external=json.loads((ROOT/'validation'/'external_gates.json').read_text())
        if args.require_external and not external['all_external_validated']:
            raise RuntimeError('External replication/SeQUeNCe gates not completed: require-external deliberately fails.')
        conclusion='LOCAL_PASS_EXTERNAL_UNVERIFIED' if not external['all_external_validated'] else 'LOCAL_PASS_EXTERNAL_GATES_PASS'
        status='PASS'
    except Exception as exc:
        status='FAIL'
        conclusion=f'FAILED: {exc}'
        print('\nERROR:',exc,file=sys.stderr)
    finally:
        report={'date_utc':datetime.now(timezone.utc).isoformat(),'mode':'smoke' if args.smoke else 'full','status':status,'conclusion':conclusion,'elapsed_s':round(time.monotonic()-start,3),'stages':results,
                'scope':'reconstructed stochastic model; not a replication of the original CAFARA figures unless original-source parity independently established'}
        out=ROOT/'validation'/'pipeline_results.json'
        out.write_text(json.dumps(report,indent=2)+'\n')
        print('\n'+json.dumps({'status':status,'conclusion':conclusion,'elapsed_s':report['elapsed_s'],'report':str(out)},indent=2),flush=True)
        if status!='PASS':raise SystemExit(1)

if __name__=='__main__':main()
