"""Separate controlled link-contention sweep; independent of main T2 run."""
from pathlib import Path
from dataclasses import replace
import argparse
import pandas as pd
from matched_event_model import Params,run_one,POLICIES

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=Path('results/data/load_sweep.csv'))
    args=p.parse_args()
    prm=Params(seeds=5,requests=50,forecast_samples=12)
    out=[]
    for rate in (1.4,15.0,60.0,120.0,240.0):
        for seed in range(5):
            for pol in POLICIES:
                d=pd.DataFrame(run_one(replace(prm,rate_per_ms=rate),.12,seed,pol,network_seed_offset=400000))
                out.append({'load_per_ms':rate,'seed':seed,'policy':pol,
                            'delivery_pct':100*d.compliant.mean(),
                            'reject_pct':100*(d.admitted==0).mean(),
                            'contention_us':d.contention_wait_us.mean(),
                            'raw_consumed':d.raw_attempts.mean()})
        print(f'Finished load {rate:g} requests/ms',flush=True)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(out).to_csv(args.out,index=False)
    print(f'Saved {len(out)} rows to {args.out}')

if __name__=='__main__':main()
