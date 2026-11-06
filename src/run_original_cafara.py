"""Execute the ORIGINAL authors' CAFARA function without modifying it.

Original sources + author's exact lookup must be supplied.  The output from
this script is the authors' code run, not the new reconstruction.  A small
smoke run establishes executable-source parity; the full published sweep and
numerical comparison to article figures are additional scientific gates.
"""
from __future__ import annotations
import argparse,hashlib,importlib,json,sys,time
from pathlib import Path
import numpy as np
import pandas as pd

REQ=['CAFARA_number_of_requests_sweep_with_contention.py','get_ad_bbpssw_lookup_result.py','SELECT_PATH_HEURISTIC_3.py','select_minimum_feasible_M_from_lookup.py']

def main():
 p=argparse.ArgumentParser();p.add_argument('--upstream',type=Path,required=True);p.add_argument('--lookup',type=Path,required=True);p.add_argument('--out',type=Path,default=Path('validation/original_cafara_smoke'));p.add_argument('--full',action='store_true',help='run the original published default request sweep instead of just 10 requests x 2 repetitions');a=p.parse_args()
 a.upstream=a.upstream.resolve();a.lookup=a.lookup.resolve();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
 missing=[str(a.upstream/f) for f in REQ if not (a.upstream/f).is_file()]
 if not a.lookup.is_file():missing.append(str(a.lookup))
 if missing:
    result={'status':'BLOCKED_MISSING_AUTHORS_INPUTS','missing':missing,'caution':'No authors code or article figures were executed'}
    (a.out/'status.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));return 2
 sys.path.insert(0,str(a.upstream))
 from CAFARA_number_of_requests_sweep_with_contention import run_cafara_main,run_request_sweep,DEFAULT_REQUEST_VALUES
 start=time.monotonic()
 if not a.full:
    summary,rep=run_cafara_main(num_requests=10,repetition=2,lookup_path=a.lookup,return_repetition_results=True)
    summary=pd.DataFrame([summary]);rep=pd.DataFrame(rep)
 else:
    summary,rep=run_request_sweep(request_values=DEFAULT_REQUEST_VALUES,lookup_path=a.lookup,output_dir=a.out/'upstream_outputs',save_detailed_logs=False,make_plots=False,show_plots=False)
 summary.to_csv(a.out/'authors_code_summary.csv',index=False);rep.to_csv(a.out/'authors_code_repetitions.csv',index=False)
 result={'status':'ORIGINAL_CODE_EXECUTED_FULL_NUMERIC_FIGURE_COMPARISON_PENDING' if a.full else 'ORIGINAL_CODE_EXECUTED_SMALL_SMOKE_ONLY',
 'full':bool(a.full),'lookup_sha256':hashlib.sha256(a.lookup.read_bytes()).hexdigest(),'code_sha256':hashlib.sha256((a.upstream/REQ[0]).read_bytes()).hexdigest(),
 'elapsed_s':round(time.monotonic()-start,2),'summary_rows':len(summary),'repetition_rows':len(rep),
 'figure_validation':'NOT_VERIFIED against digitized scientific article values; requires independent comparison under corresponding settings'}
 (a.out/'status.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
