"""Truthful external research-validation gate. Never invent missing results."""
from __future__ import annotations
import argparse,importlib.util,json,os,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PAPER='https://doi.org/10.1038/s41598-026-65444-1'
REPO='https://github.com/hlltnc/CAFARA_FARA_FINAL_MAJOR-REVISION'
REQUIRED=['CAFARA_number_of_requests_sweep_with_contention.py','get_ad_bbpssw_lookup_result.py','select_minimum_feasible_M_from_lookup.py','SELECT_PATH_HEURISTIC_3.py']

def main():
 p=argparse.ArgumentParser();p.add_argument('--upstream',type=Path);p.add_argument('--lookup',type=Path);a=p.parse_args()
 missing=[]
 if not a.upstream or not a.upstream.is_dir():missing.append('original CAFARA source checkout')
 else:missing.extend([str(a.upstream/name) for name in REQUIRED if not (a.upstream/name).is_file()])
 if not a.lookup or not a.lookup.is_file():missing.append('original authors lookup CSV')
 upstream={'status':'BLOCKED_MISSING_UPSTREAM_FILES' if missing else 'READY_FOR_ORIGINAL_EXECUTION', 'required_missing':missing,
  'meaning':'Exact published CAFARA numerical reproduction requires original physical model, source, original CSV and paper-matched RNG/settings; reconstruction does not qualify.','reference':REPO}
 if not missing:
    # An authors' CSV lookup is not paper replication: this is at most
    # an executable prerequisite. Never report the numerical article
    # reproduction as passed without actually running and comparing outputs.
    cmd=[sys.executable,'src/upstream_cafara_gate.py','--upstream',str(a.upstream),'--lookup',str(a.lookup),'--out','validation/upstream_lookup_test.json']
    r=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=180)
    upstream['lookup_gate_exit_code']=r.returncode;upstream['lookup_gate_stdout']=r.stdout[-1500:];upstream['lookup_gate_stderr']=r.stderr[-1500:]
    upstream['status']='LOOKUP_PHYSICS_PASS_PAPER_REPLICATION_PENDING' if r.returncode==0 else 'LOOKUP_PARITY_FAILED'
    # A real original-source numerical smoke is necessary but not sufficient.
    trial=subprocess.run([sys.executable,'src/run_original_cafara.py','--upstream',str(a.upstream),'--lookup',str(a.lookup),'--out','validation/original_cafara_smoke'],cwd=ROOT,text=True,capture_output=True,timeout=120)
    upstream['original_small_run_exit_code']=trial.returncode
    upstream['original_small_run_stderr']=trial.stderr[-1400:]
    upstream['original_small_run_status']='PASSED_ORIGINAL_CODE_ONLY' if trial.returncode==0 else 'FAILED_ORIGINAL_CODE'
    upstream['status']='UPSTREAM_SMALL_RUN_ONLY_PAPER_FIGURE_PARITY_PENDING' if trial.returncode==0 else 'ORIGINAL_SOURCE_EXECUTION_FAILED'
 sequence={'status':'BLOCKED_SEQUENCE_NOT_INSTALLED','version':None,'validation_level':'NOT_EXECUTED'}
 if importlib.util.find_spec('sequence') is not None:
    cmd=[sys.executable,'src/sequence_event_crosscheck.py','--out','validation/sequence_event_crosscheck.json']
    r=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=120)
    sequence={'status':'EVENT_KERNEL_TEST_PASS_FULL_NETWORK_PENDING' if r.returncode==0 else 'EVENT_KERNEL_TEST_FAILED','exit_code':r.returncode,'stdout':r.stdout[-2500:],'stderr':r.stderr[-1500:],'validation_level':'EVENT_KERNEL_ONLY'}
 result={'source_reference':PAPER,'upstream':upstream,'sequence':sequence,'all_external_validated':False,
 'reason':'No full original-paper reproduction or full SeQUeNCe network/physical-protocol parity has been executed and compared. A source/lookup check or SeQUeNCe kernel chronology is not enough.'}
 out=ROOT/'validation'/'external_gates.json';out.parent.mkdir(exist_ok=True,parents=True);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
 return 0
if __name__=='__main__':sys.exit(main())
