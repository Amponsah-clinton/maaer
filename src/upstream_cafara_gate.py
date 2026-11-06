"""Real (not inferred) original CAFARA replication gate.

Usage, after placing the upstream repository and its AD_BBPSSW CSV locally:
  python src/upstream_cafara_gate.py --upstream /path/to/original/repo \
         --lookup /path/to/AD_BBPSSW_lookup_F080_F100.csv

This script does NOT synthesize unavailable authors' results. If source or
lookup is missing, its status is BLOCKED and it exits nonzero.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from legacy_physics_reference import bell_fidelity_coherence,werner_probs,swap_bell_diagonal

REQUIRED=['CAFARA_number_of_requests_sweep_with_contention.py',
          'build_lookup_ad_bbpssw.py',
          'get_ad_bbpssw_lookup_result.py',
          'select_minimum_feasible_M_from_lookup.py',
          'SELECT_PATH_HEURISTIC_3.py']


def main():
    p=argparse.ArgumentParser();p.add_argument('--upstream',type=Path,required=True);p.add_argument('--lookup',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('validation/upstream_parity.json'))
    args=p.parse_args()
    missing=[name for name in REQUIRED if not (args.upstream/name).is_file()]
    if not args.lookup.is_file():missing.append(str(args.lookup))
    report=dict(status='BLOCKED' if missing else 'LOADED',missing_files=missing,
                source='https://github.com/hlltnc/CAFARA_FARA_FINAL_MAJOR-REVISION',
                caution='This is a lookup/parity gate, NOT a reproduction of published article figures.')
    if not missing:
        digest={name:hashlib.sha256((args.upstream/name).read_bytes()).hexdigest() for name in REQUIRED}
        report['source_sha256']=digest
        sys.path.insert(0,str(args.upstream.resolve()))
        from get_ad_bbpssw_lookup_result import load_ad_bbpssw_lookup
        df=load_ad_bbpssw_lookup(args.lookup)
        report['lookup_rows']=len(df);report['lookup_sha256']=hashlib.sha256(args.lookup.read_bytes()).hexdigest()
        necessary={'M','X','F_link','F_E2E','C_E2E'}
        if not necessary.issubset(df.columns):raise ValueError('Published lookup lacks columns: '+str(necessary-set(df.columns)))
        # The original M=0 link can be non-Bell-diagonal after amplitude
        # damping. Only M>=1 Werner-twirled rows can validate our Bell oracle.
        t=df[(df.M>=1)&(df.X<=5)].copy()
        if 'valid' in t.columns:t=t[t.valid.astype(str).str.lower().eq('true')]
        if len(t)<2:raise ValueError('No sufficient M>=1 Werner state rows to validate')
        sampled=t.sample(min(1000,len(t)),random_state=113)
        dF=[];dC=[]
        for row in sampled.itertuples(index=False):
            if row.F_link<.25 or row.F_link>1:continue
            v=np.repeat(werner_probs(float(row.F_link))[None,:],int(row.X),axis=0)
            f,c=bell_fidelity_coherence(swap_bell_diagonal(v))
            dF.append(abs(float(f)-float(row.F_E2E)));dC.append(abs(float(c)-float(row.C_E2E)))
        report.update(test_rows=len(dF),max_fidelity_delta=max(dF),max_REC_delta=max(dC))
        report['status']='PASS_PHYSICS_LOOKUP_ONLY' if max(max(dF),max(dC))<1e-6 else 'FAIL_PHYSICS_PARITY'
        report['caution']='M=0 non-Bell AD states and the original stochastic routing experiment are NOT validated by this gate.'
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['status']=='PASS_PHYSICS_LOOKUP_ONLY' else 2)

if __name__=='__main__':main()
