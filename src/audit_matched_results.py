"""Independent source-row recomputation and boundary checks for matched study."""
from __future__ import annotations
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t as student_t

POL=('Static-EGR','Memory-EGR','Static-goodput','Memory-goodput')
COLS=['delivery_pct','admitted_pct','quality_fail_pct','swap_fail_pct','deadline_fail_pct','rejected_pct','raw_per_request','contention_wait_us','stored_age_us','latency_delivered_us']


def audit(folder:Path):
    x=pd.read_csv(folder/'requests.csv');p=pd.read_csv(folder/'per_seed.csv');s=pd.read_csv(folder/'summary.csv');c=pd.read_csv(folder/'paired_contrasts.csv')
    cfg=json.loads((folder/'config.json').read_text())['params']
    expected=cfg['seeds']*cfg['requests']*len(cfg['t2_values'])*len(POL)
    assert x.shape[0]==expected,(x.shape[0],expected)
    assert not x.duplicated(['seed','request_id','t2_ms','policy']).any()
    assert len(p)==cfg['seeds']*len(cfg['t2_values'])*len(POL)
    assert len(s)==len(cfg['t2_values'])*len(POL)*len(COLS)
    assert len(c)==len(cfg['t2_values'])*4
    assert set(x.policy)==set(POL)
    assert x.groupby(['seed','t2_ms','policy']).size().eq(cfg['requests']).all()
    assert ((x.admitted==0) == (x.reason=='no_feasible_path')).all()
    assert ((x.compliant==1)==(x.reason=='quality_compliant')).all()
    assert (x.compliant<=x.admitted).all()
    assert np.all(x.raw_attempts>=0)
    assert x.loc[x.compliant==1,'observed_fidelity'].ge(.78-1e-13).all()
    assert x.loc[x.compliant==1,'observed_REC'].ge(.60-1e-13).all()
    assert x.loc[x.admitted==0,'raw_attempts'].eq(0).all()
    assert np.all(x.loc[x.admitted==1,'raw_attempts']>=1)
    assert (x.loc[x.admitted==0,'M'].isna()).all()
    assert (x.loc[x.admitted==1,'M'].notna()).all()
    assert x.reason.isin(['no_feasible_path','quality_compliant','quality_failed','swapping_failed','deadline_missed']).all()
    assert x.loc[x.swap_success==0,'observed_fidelity'].isna().all()
    assert x.loc[x.swap_success==0,'observed_REC'].isna().all()
    assert (x.loc[x.swap_success==1,'observed_REC']>=-1e-10).all()
    assert (x.loc[x.swap_success==1,'observed_REC']<=1.+1e-9).all()
    assert (x.loc[x.swap_success==1,'observed_fidelity']>=-.000001).all()
    assert (x.loc[x.swap_success==1,'observed_fidelity']<=1+1e-9).all()
    assert (x.loc[x.admitted==1,'delivery_latency_us']>=0).all()
    assert (x.loc[x.admitted==0,'delivery_latency_us'].isna()).all()
    assert (x.loc[x.admitted==1,'contention_wait_us']>=0).all()
    assert (x.loc[x.admitted==1,'raw_attempts']>=x.loc[x.admitted==1,'path_hops']).all()
    nr=0;ns=0;nc=0
    # Independently derive per seed from raw rows instead of reuse aggregate helper
    for (t,pol,seed),d in x.groupby(['t2_ms','policy','seed']):
        row=p[(p.t2_ms==t)&(p.policy==pol)&(p.seed==seed)].iloc[0]
        check={
        'delivery_pct':100*d.compliant.mean(),
        'admitted_pct':100*d.admitted.mean(),
        'quality_fail_pct':100*np.mean(d.reason=='quality_failed'),
        'swap_fail_pct':100*np.mean(d.reason=='swapping_failed'),
        'deadline_fail_pct':100*np.mean(d.reason=='deadline_missed'),
        'rejected_pct':100*np.mean(d.reason=='no_feasible_path'),
        'raw_per_request':d.raw_attempts.mean(),
        'contention_wait_us':d.contention_wait_us.mean(),
        'stored_age_us':d.wait_total_us.mean(),
        'latency_delivered_us':d.loc[d.compliant==1,'delivery_latency_us'].mean()}
        for k,v in check.items():
            if np.isnan(v): assert np.isnan(row[k]),(t,pol,seed,k)
            else: assert abs(v-row[k])<1e-8,(t,pol,seed,k,v,row[k])
        nr+=1
    for (t,pol),g in p.groupby(['t2_ms','policy']):
        for met in COLS:
            row=s[(s.t2_ms==t)&(s.policy==pol)&(s.metric==met)].iloc[0]
            a=g[met].dropna().to_numpy();n=len(a)
            if not n:continue
            mu=a.mean(); half=student_t.ppf(.975,n-1)*np.std(a,ddof=1)/np.sqrt(n)
            assert abs(row['mean']-mu)<1e-9
            assert abs(row['low']-(mu-half))<1e-9
            assert abs(row['high']-(mu+half))<1e-9
            ns+=1
    for r in c.itertuples(index=False):
        g=p[p.t2_ms==r.t2_ms].pivot(index='seed',columns='policy',values='delivery_pct')
        a=(g[r.comparison]-g[r.baseline]).to_numpy();n=len(a)
        mu=a.mean();half=student_t.ppf(.975,n-1)*np.std(a,ddof=1)/np.sqrt(n)
        assert abs(mu-r.difference_pp)<1e-9
        assert abs(r.low-(mu-half))<1e-9
        assert abs(r.high-(mu+half))<1e-9
        nc+=1
    # Exact policy equivalence in infinite memory for both matched objectives.
    v=x[np.isinf(x.t2_ms)]
    matches={}
    for base,mem in [('Static-EGR','Memory-EGR'),('Static-goodput','Memory-goodput')]:
        a=v[v.policy==base].sort_values(['seed','request_id']).reset_index(drop=True)
        b=v[v.policy==mem].sort_values(['seed','request_id']).reset_index(drop=True)
        cols=['admitted','compliant','reason','raw_attempts','purification_failures','swap_success','path_hops','M','delivery_latency_us','observed_fidelity','observed_REC']
        for col in cols:
            aa=a[col];bb=b[col]
            if col in ['reason']:
                assert (aa==bb).all(),(base,mem,col)
            else:
                assert np.allclose(aa,bb,rtol=0,atol=1e-12,equal_nan=True),(base,mem,col)
        matches[mem]=len(a)
    state={'status':'PASS computational consistency','n_request_policy_records':len(x),'n_seed_summaries':nr,'n_confidence_intervals':ns,'n_paired_contrasts':nc,
           'nonequivalence_issues':'No upstream CAFARA full-run parity; no SeQUeNCe network-model validation',
           'events':{'raw_generation_attempts':int(x.raw_attempts.sum()),'purification_failures':int(x.purification_failures.sum()),
                     'swapping_failures':int(np.sum(x.reason=='swapping_failed')),
                     'contended_admissions':int(np.sum(x.contention_wait_us>0)),'rejected_requests':int(np.sum(x.admitted==0))},
           'infinite_memory_parity_comparisons':matches}
    return state

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--data',type=Path,default=Path('results/data'));ap.add_argument('--out',type=Path,default=Path('validation/numeric_audit.json'))
    arg=ap.parse_args();r=audit(arg.data);arg.out.parent.mkdir(parents=True,exist_ok=True);arg.out.write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
