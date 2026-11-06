"""Research prototype: isolate asynchronous-memory waiting in CAFARA-like routing.

Not a reimplementation of the authors' full router. The original team's BBPSSW,
network control and routing workflow are not silently claimed to be reproduced.
A compatible CSV reader can use their published lookup, subject to zero-wait
parity checks and explicit additional Bell-diagonal model assumptions.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from functools import lru_cache
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import t as student_t

# Four Bell states in the order Phi+, Phi-, Psi+, Psi-.
# The error labels form Z2 x Z2, so ideal corrected swapping = XOR convolution.
_H = np.array([[1,1,1,1], [1,1,-1,-1], [1,-1,1,-1], [1,-1,-1,1]],dtype=float)


def shannon(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    return -np.sum(np.where(p > 0, p * np.log2(np.maximum(p, 1e-300)), 0.0), axis=-1)


def werner_probs(fidelity: float) -> np.ndarray:
    if not 0.25 <= fidelity <= 1.0:
        raise ValueError('Werner fidelity must lie in [0.25,1]')
    q = (1.0 - fidelity) / 3.0
    return np.array([fidelity, q, q, q], dtype=float)


def bell_fidelity_coherence(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(p, float)
    # In computational basis, diagonal populations are a,a,b,b.
    a = (p[..., 0] + p[..., 1]) / 2.0
    b = (p[..., 2] + p[..., 3]) / 2.0
    diag = np.stack([a, b, b, a], axis=-1)
    rec = shannon(diag) - shannon(p)
    return p[..., 0], np.maximum(rec, 0.0)


def phase_dephase_werner(f: float, age_seconds: np.ndarray, t2_seconds: float) -> np.ndarray:
    """Exact one-qubit phase damping of an initial Bell-diagonal Werner pair.

    Assumes exactly ONE end of the pair experiences the stated effective memory
    dephasing time. The phase-flip probability is (1-exp(-age/T2))/2.
    """
    age = np.asarray(age_seconds, float)
    if np.any(age < 0) or t2_seconds <= 0:
        raise ValueError('age must be nonnegative and T2 positive')
    lam = np.exp(-age / t2_seconds) if np.isfinite(t2_seconds) else np.ones_like(age)
    q = (1.0 - f)/3.0
    z = (f + q) / 2.0
    delta = (f - q)*lam/2.0
    return np.stack([z+delta, z-delta, np.full_like(lam, q), np.full_like(lam, q)], axis=-1)


def swap_bell_diagonal(pairs: np.ndarray) -> np.ndarray:
    """Exact ideal entanglement-swapping chain of Bell-diagonal pairs.

    Input shape (..., X, 4); output shape (..., 4).
    """
    pairs = np.asarray(pairs, float)
    if pairs.ndim < 2 or pairs.shape[-1] != 4 or pairs.shape[-2] < 1:
        raise ValueError('Expected (..., number_of_edges, 4)')
    transformed = pairs @ _H.T
    return np.prod(transformed, axis=-2) @ _H.T / 4.0


def final_quality(f_link: float, ages: np.ndarray, t2: float) -> tuple[np.ndarray,np.ndarray]:
    final = swap_bell_diagonal(phase_dephase_werner(f_link, ages, t2))
    return bell_fidelity_coherence(final)


def amplitude_damping_twirl_fidelity(f: float, tau_over_t1: float) -> float:
    """One-sided amplitude damping, then Werner twirling (fidelity preserving)."""
    if tau_over_t1 < 0: raise ValueError('negative tau/T1')
    gamma = 1.0 - math.exp(-tau_over_t1)
    phi = np.array([1,0,0,1], complex) / math.sqrt(2)
    rho = f*np.outer(phi, phi.conj()) + ((1-f)/3)*(np.eye(4)-np.outer(phi,phi.conj()))
    k0 = np.array([[1,0],[0,math.sqrt(1-gamma)]],complex)
    k1 = np.array([[0,math.sqrt(gamma)],[0,0]],complex)
    # One-sided amplitude damping on second qubit.
    out = np.zeros((4,4),complex)
    for k in (k0,k1):
        K = np.kron(np.eye(2),k)
        out += K @ rho @ K.conj().T
    return float(np.real(phi.conj() @ out @ phi))


def bbpssw_one_round(f: float) -> tuple[float,float]:
    # Werner-state BBPSSW recurrence (conditional success; no gate errors).
    q=(1-f)/3
    prob=f*f+2*f*q+5*q*q
    return (f*f+q*q)/prob, prob


@dataclass(frozen=True)
class LookupRow:
    f_link: float
    f_e2e: float
    c_e2e: float
    raw_pair_factor: float
    p_pur: float


class AnalyticLookup:
    """Self-contained approximation of AD+twirl+BBPSSW+ideal swapping."""
    source_name='analytic (NOT authors exact results)'

    @lru_cache(maxsize=200000)
    def get(self, source_fidelity: float, tau_over_t1: float, rounds: int, hops: int) -> Optional[LookupRow]:
        f=amplitude_damping_twirl_fidelity(source_fidelity, tau_over_t1)
        if f <= 0.5: return None
        p_success=1.0
        for _ in range(rounds):
            f,p=bbpssw_one_round(f)
            p_success*=p
        pb = np.broadcast_to(werner_probs(f),(hops,4))
        final = swap_bell_diagonal(pb)
        ff,cc=bell_fidelity_coherence(final)
        return LookupRow(f_link=f, f_e2e=float(ff), c_e2e=float(cc),
                         raw_pair_factor=2**rounds/p_success, p_pur=p_success)


class PublishedLookup:
    """Read the authors' separately published AD_BBPSSW CSV without extrapolation.

    The source-to-physical-world adapter is approximate. Before interpreting
    its outcomes as related to the full CAFARA method, run --validate-lookup.
    """
    source_name='authors CSV: original lookup + extra Bell-diagonal waiting model'

    def __init__(self, path: str | Path):
        df=pd.read_csv(path)
        required={'source_fidelity','tau_over_T1','M','X','F_link','F_E2E','C_E2E','raw_pair_factor_per_link','P_pur_link','valid'}
        if not required.issubset(df.columns):
            raise ValueError(f'Authors CSV missing columns: {required-set(df.columns)}')
        df=df.loc[df['valid'].astype(str).str.lower().eq('true')].copy()
        if df.empty: raise ValueError('Authors lookup has no valid rows')
        self.df=df
        self.f_values=np.sort(df.source_fidelity.unique())
        self.grids={}
        for key,part in df.groupby(['source_fidelity','M','X']):
            self.grids[(float(key[0]),int(key[1]),int(key[2]))]=part.sort_values('tau_over_T1')

    def get(self, source_fidelity: float, tau_over_t1: float, rounds: int, hops: int) -> Optional[LookupRow]:
        f=float(self.f_values[np.argmin(np.abs(self.f_values-source_fidelity))])
        part=self.grids.get((f,int(rounds),int(hops)))
        if part is None: return None
        xp=part.tau_over_T1.to_numpy(float)
        if tau_over_t1 < xp[0]-1e-12 or tau_over_t1 > xp[-1]+1e-12: return None
        def interp(k):return float(np.interp(tau_over_t1,xp,part[k].to_numpy(float)))
        f_link=interp('F_link'); p_pur=interp('P_pur_link')
        if not(0.25 <= f_link <= 1 and p_pur > 0):return None
        return LookupRow(f_link,interp('F_E2E'),interp('C_E2E'),2**rounds/p_pur,p_pur)


def validate_lookup(lookup:PublishedLookup, outfile:Path, max_rows:int=3000) -> dict:
    """Zero-wait Bell-diagonal identity test against original E2E columns.

    A mismatch prohibits treating this simplified dephasing model as an exact
    physical continuation of the authors' full state model.
    """
    sampled=lookup.df.sample(n=min(max_rows,len(lookup.df)), random_state=17)
    records=[]
    for row in sampled.itertuples(index=False):
        if not 0.25 <= float(row.F_link) <= 1:continue
        p=swap_bell_diagonal(np.broadcast_to(werner_probs(float(row.F_link)),(int(row.X),4)))
        ff,cc=bell_fidelity_coherence(p)
        records.append({'source_fidelity':float(row.source_fidelity),'X':int(row.X),'M':int(row.M),
                        'tau_over_T1':float(row.tau_over_T1),'fidelity_abs_error':abs(float(ff)-float(row.F_E2E)),
                        'rec_abs_error':abs(float(cc)-float(row.C_E2E))})
    report=pd.DataFrame(records)
    outfile.parent.mkdir(parents=True,exist_ok=True)
    report.to_csv(outfile,index=False)
    out={'n':len(records),'max_fidelity_error':float(report.fidelity_abs_error.max()),
         'max_rec_error':float(report.rec_abs_error.max()),'passed_1e-4':bool((report[['fidelity_abs_error','rec_abs_error']].max().max())<1e-4)}
    (outfile.parent/'lookup_validation_summary.json').write_text(json.dumps(out,indent=2))
    return out


@dataclass(frozen=True)
class Config:
    seeds: int = 24
    requests_per_seed: int = 110
    n_nodes: int = 16
    candidate_paths: int = 3
    max_rounds: int = 4
    fc_threshold: float = 0.80
    rec_threshold: float = 0.70
    t1_ms: float = 1.0
    t2_ms_values: tuple[float,...] = (0.08,0.12,0.20,0.35,0.60,1.00)
    forecast_samples: int = 96
    forecast_reliability: float = 0.85
    capacity: int = 800
    demand: int = 10
    local_prep_us: float = 30.0
    swap_us_per_node: float = 10.0
    max_latency_ms: float = 5.0
    seed_base: int = 18011
    source_fidelities: tuple[float,...] = (0.96,0.97,0.98,0.99,1.00)


def make_network(n:int, seed:int)->nx.Graph:
    """Connected sparse Waxman-like random geometric graph; not authors topology."""
    rng=np.random.default_rng(seed)
    xy=rng.uniform(0,1,(n,2))
    d=np.linalg.norm(xy[:,None,:]-xy[None,:,:],axis=-1)
    g=nx.Graph();g.add_nodes_from(range(n))
    # Start from minimum spanning tree to guarantee connectivity.
    complete=nx.Graph()
    for i in range(n):
        for j in range(i+1,n):complete.add_edge(i,j,weight=float(d[i,j]))
    g.add_edges_from(nx.minimum_spanning_tree(complete).edges())
    # Add geographically biased edges until average degree is around 3.5.
    edges=[(i,j) for i in range(n) for j in range(i+1,n) if not g.has_edge(i,j)]
    w=np.array([np.exp(-3*d[i,j]) for i,j in edges]);w/=w.sum()
    k=min(len(edges),max(0,round(1.8*n)-g.number_of_edges()))
    for ix in rng.choice(len(edges),size=k,replace=False,p=w):g.add_edge(*edges[int(ix)])
    for i,j in g.edges():
        g[i][j]['length_km']=float(0.6+2.2*d[i,j])
        # Predictable but heterogeneous entanglement-generation success.
        g[i][j]['p_success']=float(np.clip(0.93*np.exp(-0.17*g[i][j]['length_km']),0.45,0.91))
    return g


def candidate_routes(g:nx.Graph, source:int, target:int, k:int)->list[list[int]]:
    try:
        paths=list(nx.edge_disjoint_paths(g,source,target))
    except (nx.NetworkXNoPath,nx.NetworkXError):return []
    paths.sort(key=lambda p:(len(p),sum(g[u][v]['length_km'] for u,v in zip(p[:-1],p[1:]))))
    return paths[:k]


def route_spec(g:nx.Graph, path:list[int], cfg:Config):
    lengths=np.array([g[u][v]['length_km'] for u,v in zip(path[:-1],path[1:])])
    p=np.array([g[u][v]['p_success'] for u,v in zip(path[:-1],path[1:])])
    period=(cfg.local_prep_us*1e-6)+(2*lengths*1000/2e8)
    t_expect=float(max(period/p))
    swap=(len(path)-2)*cfg.swap_us_per_node*1e-6
    return p, period, t_expect,swap


def ready_times(rng:np.random.Generator,p:np.ndarray,period:np.ndarray,n:int)->np.ndarray:
    return rng.geometric(p,size=(n,len(p)))*period[None,:]


def find_choice(lookup, source_f:float, tau_over_t1:float, path:list[int], spec, cfg:Config,
                t2_seconds:float, forecast_times:np.ndarray|None,
                strategy:str, forecast_cache:dict|None=None) -> Optional[dict]:
    p,period,t_expect,t_swap=spec
    hops=len(p)
    if strategy not in {"static","chance","goodput"}: raise ValueError("Invalid strategy")
    if strategy!="static":
        assert forecast_times is not None
        ages=np.maximum(forecast_times.max(axis=1,keepdims=True)-forecast_times,0)
    best=None
    for m in range(cfg.max_rounds+1):
        row=lookup.get(source_f,tau_over_t1,m,hops)
        if row is None: continue
        required=math.ceil(cfg.demand*row.raw_pair_factor)
        if required>cfg.capacity:continue
        # A shared candidate latency rule; do not vary other physics in this study.
        purif_time=m * 2.0 * sum(period)
        t_total=t_expect + t_swap + purif_time
        if t_total>cfg.max_latency_ms*1e-3:continue
        if strategy!='static':
            if forecast_cache is not None and m in forecast_cache:
                probability=forecast_cache[m]
            else:
                F,C=final_quality(row.f_link,ages,t2_seconds)
                probability=float(np.mean((F>=cfg.fc_threshold)&(C>=cfg.rec_threshold)))
                if forecast_cache is not None:forecast_cache[m]=probability
            if strategy=='chance' and probability<cfg.forecast_reliability:continue
            if strategy=='goodput' and probability<=0: continue
        else:
            if row.f_e2e<cfg.fc_threshold or row.c_e2e<cfg.rec_threshold:continue
            probability=np.nan
        score=probability/t_total if strategy=='goodput' else 1.0/t_total
        option={'path':path,'M':m,'f_link':row.f_link,'f_static':row.f_e2e,'c_static':row.c_e2e,
                'raw_pairs':required,'t_expected':t_total,'rate':1.0/t_total,
                'predicted_reliability':probability,'score':score}
        if strategy!='goodput': return option # preserve minimal-M admission for static/chance
        if best is None or option['score']>best['score']:best=option
    return best


def simulate_one_seed(cfg:Config, seed_idx:int, t2_ms:float, lookup) -> list[dict]:
    base=cfg.seed_base+seed_idx
    g=make_network(cfg.n_nodes,base)
    traffic_rng=np.random.default_rng(base+1_000_000)
    # Separate, independent random streams for the predictive forecast and the
    # held-out realization. Common realization for both policies (paired design).
    results=[]
    route_cache={}
    for r in range(cfg.requests_per_seed):
        src,dst=traffic_rng.choice(cfg.n_nodes,2,replace=False)
        source_f=float(traffic_rng.choice(cfg.source_fidelities))
        pair=(int(src),int(dst))
        if pair not in route_cache:route_cache[pair]=candidate_routes(g,*pair,cfg.candidate_paths)
        paths=route_cache[pair]
        eligible={}
        realization={}
        for path_idx,path in enumerate(paths):
            spec=route_spec(g,path,cfg)
            p,period,t_expect,t_swap=spec
            tau_over_t1=t_expect/(cfg.t1_ms*1e-3)
            # Each request/path receives the same actual link realization for
            # both policies, independent of which one selects it.
            rand=np.random.default_rng(base*10_000_000+r*41+path_idx*13+3)
            real=ready_times(rand,p,period,1)[0]
            forecast_rng=np.random.default_rng(base*10_000_000+r*41+path_idx*13+7)
            forecast=ready_times(forecast_rng,p,period,cfg.forecast_samples)
            realization[tuple(path)]=real
            forecast_cache={}
            for strategy,policy in [('static','Static CAFARA-style'),('chance','Waiting-aware constraint'),('goodput','Waiting-aware goodput')]:
                choice=find_choice(lookup,source_f,tau_over_t1,path,spec,cfg,t2_ms*1e-3,forecast,strategy,forecast_cache)
                if choice is not None:
                    eligible.setdefault(policy,[]).append(choice)
        for policy in ['Static CAFARA-style','Waiting-aware constraint','Waiting-aware goodput']:
            # Same route ranking objective for both; only eligibility changes.
            choices=eligible.get(policy,[])
            selection=max(choices,key=lambda x:(x['score'],-x['M'])) if choices else None
            admitted=selection is not None
            f_rec=c_rec=np.nan
            compliant=False; pairs=0; rounds=np.nan; path_len=np.nan; waiting_us=np.nan
            if admitted:
                t=realization[tuple(selection['path'])]
                ages=t.max()-t
                f_rec,c_rec=final_quality(selection['f_link'],ages[None,:],t2_ms*1e-3)
                f_rec=float(f_rec[0]); c_rec=float(c_rec[0])
                compliant=(f_rec>=cfg.fc_threshold and c_rec>=cfg.rec_threshold)
                pairs=selection['raw_pairs'];rounds=selection['M'];path_len=len(selection['path'])-1
                waiting_us=float(np.sum(ages)*1e6)
            results.append({'seed':base,'request_id':r,'t2_ms':t2_ms,'policy':policy,
                            'admitted':int(admitted),'compliant':int(compliant),
                            'violating':int(admitted and not compliant),'fidelity':f_rec,
                            'coherence':c_rec,'raw_pairs':pairs,'rounds':rounds,
                            'path_hops':path_len,'aggregate_wait_us':waiting_us,
                            'candidate_count':len(paths)})
    return results


def aggregate(raw:pd.DataFrame)->tuple[pd.DataFrame,pd.DataFrame]:
    rows=[]
    for (t2,pol,seed), grp in raw.groupby(['t2_ms','policy','seed'],sort=True):
        admitted=int(grp.admitted.sum());n=len(grp)
        selected=grp.loc[grp.admitted==1]
        rows.append({'t2_ms':t2,'policy':pol,'seed':seed,'n_requests':n,
                     'delivered_pct':100*grp.compliant.sum()/n,
                     'admission_pct':100*admitted/n,
                     'violation_pct':100*grp.violating.sum()/admitted if admitted else np.nan,
                     'fidelity_admitted':selected.fidelity.mean(),
                     'coherence_admitted':selected.coherence.mean(),
                     'raw_pairs_per_request':grp.raw_pairs.mean(),
                     'rounds_admitted':selected.rounds.mean(),
                     'avg_wait_us':selected.aggregate_wait_us.mean()})
    per_seed=pd.DataFrame(rows)
    summaries=[]
    metrics=['delivered_pct','admission_pct','violation_pct','fidelity_admitted','coherence_admitted','raw_pairs_per_request','rounds_admitted','avg_wait_us']
    for (t2,pol),g in per_seed.groupby(['t2_ms','policy'],sort=True):
        for metric in metrics:
            a=g[metric].dropna().to_numpy(float)
            n=len(a);mean=float(np.mean(a)) if n else np.nan
            half=float(student_t.ppf(.975,n-1)*np.std(a,ddof=1)/math.sqrt(n)) if n>=2 else np.nan
            summaries.append({'t2_ms':t2,'policy':pol,'metric':metric,'mean':mean,'ci95_low':mean-half,'ci95_high':mean+half,'n_seeds':n})
    return per_seed,pd.DataFrame(summaries)


def paired_differences(per_seed:pd.DataFrame)->pd.DataFrame:
    out=[]
    for t2,g in per_seed.groupby('t2_ms'):
        piv=g.pivot(index='seed',columns='policy',values='delivered_pct').dropna()
        for policy in ['Waiting-aware constraint','Waiting-aware goodput']:
            differences=(piv[policy]-piv['Static CAFARA-style']).to_numpy(float)
            n=len(differences); mu=float(np.mean(differences));
            half=float(student_t.ppf(.975,n-1)*np.std(differences,ddof=1)/math.sqrt(n)) if n>1 else np.nan
            out.append({'t2_ms':t2,'policy':policy,'mean_difference_pp':mu,'ci95_low':mu-half,'ci95_high':mu+half,
                        'n_paired_seeds':n,'probability_positive':float(np.mean(differences>0))})
    return pd.DataFrame(out)


def main():
    ap=argparse.ArgumentParser(description='Reproducible quantum memory-waiting research pilot')
    ap.add_argument('--mode',choices=['analytic','authors'],default='analytic')
    ap.add_argument('--lookup',type=Path)
    ap.add_argument('--validate-lookup',action='store_true')
    ap.add_argument('--seeds',type=int,default=24)
    ap.add_argument('--requests',type=int,default=110)
    ap.add_argument('--forecast-samples',type=int,default=96)
    ap.add_argument('--t2-ms',nargs='+',type=float,default=[.08,.12,.20,.35,.60,1.00])
    ap.add_argument('--out',type=Path,default=Path('results/data'))
    args=ap.parse_args()
    if args.seeds<2 or args.requests<=0 or args.forecast_samples<8 or any(x<=0 for x in args.t2_ms):
        ap.error('Need >=2 seeds, >0 requests, >=8 forecasts, positive T2')
    args.out.mkdir(parents=True,exist_ok=True)
    if args.mode=='authors':
        if not args.lookup:ap.error('--lookup PATH required for mode=authors')
        lookup=PublishedLookup(args.lookup)
        parity=validate_lookup(lookup,args.out/'authors_lookup_parity.csv')
        print('Authors lookup zero-wait parity:',parity,flush=True)
        if not parity['passed_1e-4']:
            raise RuntimeError('Bell-diagonal zero-wait parity failed. Do not interpret extension as exact continuation of authors model.')
        if args.validate_lookup:return
    else:
        lookup=AnalyticLookup()
        if args.validate_lookup:ap.error('Use --mode authors with --validate-lookup')
    cfg=Config(seeds=args.seeds,requests_per_seed=args.requests,
               forecast_samples=args.forecast_samples,t2_ms_values=tuple(args.t2_ms))
    (args.out/'run_config.json').write_text(json.dumps({'config':asdict(cfg),'lookup_mode':lookup.source_name,
        'model_scope':'Finite-memory waiting phase dephasing only; NO stochastic swapping failures, contention or controller delays',
        'statistical_unit':'independent seeded network topology / traffic repetition'},indent=2))
    raw=[]
    for t2 in cfg.t2_ms_values:
        print(f'T2={t2:g} ms:',end=' ',flush=True)
        for seed in range(cfg.seeds):
            raw.extend(simulate_one_seed(cfg,seed,t2,lookup))
            if seed%6==5:print(seed+1,end=' ',flush=True)
        print('',flush=True)
    raw=pd.DataFrame(raw)
    per_seed,summary=aggregate(raw)
    paired=paired_differences(per_seed)
    raw.to_csv(args.out/'request_level.csv',index=False)
    per_seed.to_csv(args.out/'per_seed_metrics.csv',index=False)
    summary.to_csv(args.out/'summary_95ci.csv',index=False)
    paired.to_csv(args.out/'paired_effect_95ci.csv',index=False)
    print('\nPaired difference in quality-compliant delivery (percentage points):\n',
          paired[['t2_ms','policy','mean_difference_pp','ci95_low','ci95_high']].to_string(index=False))
    print('Saved to',args.out.resolve())

if __name__=='__main__':main()
