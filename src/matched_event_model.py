"""Matched-objective, resource-contending, stochastic quantum network experiment.

Scientifically honest scope:
* Reconstructs a CAFARA-LIKE minimum-purification/max-EGR routing strategy using
  an analytic Werner/AD-twirl/BBPSSW model, NOT original article's full solver.
* Only NEW quality mechanism: age-dependent phase damping of stored pairs.
* Stochastic generation, recursive purification success and swapping failure.
* Shared edge-generation channel and finite outstanding reservation queue.
* No hardware results, detector/gate noise, controller delay, or full qubit occupancy.
* All 4 policies see the same exogenous demand per network seed; each has its
  own causal contention trajectory. No clairvoyant use of realized link times.
"""
from __future__ import annotations
import argparse, json, math, hashlib
from dataclasses import dataclass, asdict, replace
from pathlib import Path
import numpy as np
import pandas as pd
import networkx as nx
from scipy.stats import t as student_t
from legacy_physics_reference import (make_network, candidate_routes,
    amplitude_damping_twirl_fidelity, bbpssw_one_round,
    werner_probs, swap_bell_diagonal, bell_fidelity_coherence, final_quality)

POLICIES = ('Static-EGR', 'Memory-EGR', 'Static-goodput', 'Memory-goodput')

@dataclass(frozen=True)
class Params:
    seeds:int=8
    requests:int=75
    nodes:int=12
    rate_per_ms:float=60.0
    max_rounds:int=2
    max_paths:int=3
    max_edge_queue:int=2
    t1_ms:float=2.0
    t2_values:tuple[float,...]=(0.06, 0.12, 0.24, 0.48, float('inf'))
    f_min:float=0.78
    c_min:float=0.60
    swap_prob:float=0.96
    pur_time_us:float=6.0
    base_prep_us:float=16.0
    max_deadline_ms:float=2.5
    raw_budget:int=400
    forecast_samples:int=24
    source_fidelity:float=0.985
    seed_base:int=31091


def state_quality(link_f, ages_us, t2_ms):
    """Ideal Bell-diagonal swaps and ONE qubit of each pair in memory (specified)."""
    a=np.asarray(ages_us,dtype=float)
    f,c=final_quality(link_f, a*1e-6, t2_ms*1e-3)
    return float(np.asarray(f)),float(np.asarray(c))


def purified_state(f_initial, rounds):
    out=f_initial; success_probs=[]
    for _ in range(rounds):
        out,p=bbpssw_one_round(out)
        success_probs.append(float(p))
    return out,success_probs


def expected_raw_and_time(probs, attempt_time_us, pur_time_us):
    """Recursive production with regeneration after failed BBPSSW rounds."""
    raw=1.0
    tm=attempt_time_us
    for p in probs:
        raw=2.0*raw/p
        tm=(2.0*tm+pur_time_us)/p
    return raw,tm


def generate_link_pair(rng, p_link, period_us, success_prob_levels,
                       pur_time_us, max_raw=4000):
    """Generate one purified link pair with conditional BBPSSW success.

    The physical protocol is a renewal tree: two successful level-k inputs are
    created before each level-k+1 attempt. If purification fails, regenerate.
    Each raw elementary pair takes geometrically many independent attempts.
    Important modelling limit: intra-purification input storage is not aged.
    """
    count=0
    elapsed=0.
    failed=0
    def produce(level):
        nonlocal count,elapsed,failed
        if level==0:
            tries=int(rng.geometric(p_link))
            count += tries
            elapsed += tries*period_us
            if count>max_raw:raise RuntimeError('generation_raw_limit')
            return
        while True:
            produce(level-1)
            produce(level-1)
            elapsed+=pur_time_us
            if rng.random()<success_prob_levels[level-1]:return
            failed+=1
    try: produce(len(success_prob_levels))
    except RuntimeError:
        return float('inf'),count,failed,False
    return elapsed,count,failed,True


def make_workload(g, prm, seed):
    rng=np.random.default_rng(seed+1_000_000)
    time=0.; out=[]
    for i in range(prm.requests):
        time+=float(rng.exponential(1000/prm.rate_per_ms))  # microseconds
        source,dest=rng.choice(prm.nodes,2,replace=False)
        out.append((time,int(source),int(dest),i))
    return out


def edge_profile(g,u,v,prm):
    d=g[u][v]['length_km']
    # Source: earlier model's distance-dependent link success; one round trip.
    p=float(g[u][v]['p_success'])
    period=prm.base_prep_us + 2*d*1000/200  # km->m and 200 m/us group speed
    return p,period


def stable_rng(seed,*components):
    b='|'.join(map(str,(seed,)+components)).encode()
    key=int.from_bytes(hashlib.blake2b(b,digest_size=8).digest(),'little')
    return np.random.default_rng(key)


def link_details(g,path,prm):
    edges=[tuple(sorted((u,v))) for u,v in zip(path[:-1],path[1:])]
    return edges,[edge_profile(g,*edge,prm) for edge in edges]


def select_plan(g, workload_row, busy, queues, prm, t2_ms, policy, seed):
    arrival,src,dst,rid=workload_row
    age_aware=policy.startswith('Memory')
    goodput=policy.endswith('goodput')
    # These routes depend only on the immutable topology, endpoints and k.
    # Caching avoids rebuilding a NetworkX max-flow on every policy, seed
    # replicate and memory-coherence setting. No selection rules change.
    cache=g.graph.setdefault('_candidate_routes_cache',{})
    key=(src,dst,prm.max_paths)
    if key not in cache:
        cache[key]=candidate_routes(g,src,dst,prm.max_paths)
    routes=cache[key]
    potential=[]
    for route_i,path in enumerate(routes):
        edges,profiles=link_details(g,path,prm)
        # Queued requests older than this arrival retain their reservations.
        if any(sum(1 for v in queues[e] if v>arrival+1e-9)>=prm.max_edge_queue
               for e in edges):continue
        if len(edges)>6:continue
        # A single common source/AD model, same for all policies.
        # Markovian amplitude damping BEFORE purification.  We explicitly
        # Werner-twirl even M=0; this is NOT the article's exact M=0 model.
        initial_f=[]
        for e,(_,period) in zip(edges,profiles):
            info=g.edges[e]
            if '_initial_fidelity_cache' not in info:
                info['_initial_fidelity_cache']=amplitude_damping_twirl_fidelity(prm.source_fidelity, (period/1000)/prm.t1_ms)
            initial_f.append(info['_initial_fidelity_cache'])
        # Keep homogeneous effective path fidelity for an isolated timing test.
        f0=min(initial_f)
        for m in range(prm.max_rounds+1):
            fm,ps=purified_state(f0,m)
            end_predict=[]; raw_predict=0
            for e,(p,period) in zip(edges,profiles):
                raw,t_pred=expected_raw_and_time(ps,period/p,prm.pur_time_us)
                end_predict.append(max(arrival,busy[e])+t_pred)
                raw_predict+=raw
            if raw_predict>prm.raw_budget:continue
            max_end=max(end_predict)
            swap_time=(len(edges)-1)*prm.pur_time_us
            predicted_finish=max_end+swap_time
            duration=predicted_finish-arrival
            if duration>prm.max_deadline_ms*1000:continue
            ages=np.maximum(max_end-np.asarray(end_predict),0.0)
            fbase,cbase=state_quality(fm,np.zeros(len(edges)),float('inf'))
            if fbase<prm.f_min or cbase<prm.c_min:continue
            if age_aware:
                f_age,c_age=state_quality(fm,ages,t2_ms)
                if not goodput and (f_age<prm.f_min or c_age<prm.c_min):continue
            if goodput:
                # Monte Carlo forecast depends only on available queue and
                # geometry, independent of held-out realized event streams.
                forecast_rng=stable_rng(seed,rid,route_i,m,'forecast')
                forecasts=[]
                for e,(p,period) in zip(edges,profiles):
                    rr=expected_raw_and_time(ps,period/p,prm.pur_time_us)[0]
                    draws=forecast_rng.geometric(p,size=(prm.forecast_samples,max(1,int(math.ceil(rr)))))
                    forecasts.append(max(arrival,busy[e]) + draws.sum(axis=1)*period + prm.pur_time_us*m)
                es=np.stack(forecasts,axis=1)
                ages_draws=np.maximum(es.max(axis=1,keepdims=True)-es,0.0)
                if age_aware:
                    F,C=final_quality(fm,ages_draws*1e-6,t2_ms*1e-3)
                    valid=int(np.sum((F>=prm.f_min)&(C>=prm.c_min)))
                else:
                    valid=prm.forecast_samples
                p_good=(valid/prm.forecast_samples)*(prm.swap_prob**(len(edges)-1))
                if p_good==0:continue
                score=p_good/duration
            else:
                score=(prm.swap_prob**(len(edges)-1))/duration
            potential.append(dict(path=path,edges=edges,profiles=profiles,m=m,
                                  fm=fm,ps=ps,score=score,predicted_finish=predicted_finish,
                                  predicted_raw=raw_predict,predicted_quality=(fbase,cbase)))
            # EGR: retain first feasible M for each path, strictly matched rule.
            if not goodput:break
    return max(potential,key=lambda x:(x['score'],-x['m']),default=None)


def run_one(prm:Params, t2_ms, seed_idx, policy, network_seed_offset=0):
    seed=prm.seed_base+seed_idx+network_seed_offset
    g=make_network(prm.nodes,seed)
    work=make_workload(g,prm,seed)
    busy={tuple(sorted(e)):0. for e in g.edges()}
    queues={e:[] for e in busy}
    raw=[]
    for arrival,src,dst,rid in work:
        for e in queues: queues[e]=[v for v in queues[e] if v>arrival+1e-9]
        job=(arrival,src,dst,rid)
        plan=select_plan(g,job,busy,queues,prm,t2_ms,policy,seed)
        rec=dict(seed=seed,request_id=rid,t2_ms=t2_ms,policy=policy,
                 arrival_us=arrival,admitted=0,compliant=0,reason='no_feasible_path',
                 observed_fidelity=np.nan,observed_REC=np.nan,raw_attempts=0,
                 purification_failures=0,swap_success=0,path_hops=0,M=np.nan,
                 wait_total_us=np.nan,delivery_latency_us=np.nan, contention_wait_us=0.)
        if plan is None:
            raw.append(rec);continue
        rec['admitted']=1;rec['M']=plan['m'];rec['path_hops']=len(plan['edges'])
        realized=[]; total_attempts=0; total_fail=0; contention=0.
        # All raw attempts for this job are truly simulated; per-edge channel
        # occupancy and queue reservations persist across future arrivals.
        for e,(p,period) in zip(plan['edges'],plan['profiles']):
            start=max(arrival,busy[e]);contention+=start-arrival
            rng=stable_rng(seed,rid,e,plan['m'],'execution')
            tm,count,fail,ok=generate_link_pair(rng,p,period,plan['ps'],prm.pur_time_us)
            end=start+tm
            busy[e]=end
            queues[e].append(end)
            realized.append(end)
            total_attempts+=count;total_fail+=fail
        rec['raw_attempts']=total_attempts;rec['purification_failures']=total_fail
        rec['contention_wait_us']=contention
        final=max(realized)
        ages=np.maximum(final-np.asarray(realized),0)
        rec['wait_total_us']=float(np.sum(ages))
        swap_time=(len(plan['edges'])-1)*prm.pur_time_us
        rec['delivery_latency_us']=float(final+swap_time-arrival)
        if rec['delivery_latency_us']>prm.max_deadline_ms*1000:
            rec['reason']='deadline_missed';raw.append(rec);continue
        swap_rng=stable_rng(seed,rid,plan['path'],'swap')
        swap_ok=all(swap_rng.random()<prm.swap_prob for _ in range(len(plan['edges'])-1))
        rec['swap_success']=int(swap_ok)
        if not swap_ok:
            rec['reason']='swapping_failed';raw.append(rec);continue
        f,c=state_quality(plan['fm'],ages,t2_ms)
        rec['observed_fidelity']=f;rec['observed_REC']=c
        rec['compliant']=int(f>=prm.f_min and c>=prm.c_min)
        rec['reason']='quality_compliant' if rec['compliant'] else 'quality_failed'
        raw.append(rec)
    return raw


def run_experiment(prm:Params, output:Path, load_sweep=False):
    output.mkdir(parents=True,exist_ok=True)
    data=[]
    for t2 in prm.t2_values:
        print(f'T2={t2} ms',flush=True)
        for k in range(prm.seeds):
            for pol in POLICIES:
                data.extend(run_one(prm,t2,k,pol))
    raw=pd.DataFrame(data)
    raw.to_csv(output/'requests.csv',index=False)
    per=[]
    for (t2,pol,seed),d in raw.groupby(['t2_ms','policy','seed']):
        n=len(d);ad=int(d.admitted.sum())
        per.append(dict(t2_ms=t2,policy=pol,seed=seed,n=n,
                        delivery_pct=100*d.compliant.sum()/n,
                        admitted_pct=100*ad/n,
                        quality_fail_pct=100*(d.reason=='quality_failed').sum()/n,
                        swap_fail_pct=100*(d.reason=='swapping_failed').sum()/n,
                        deadline_fail_pct=100*(d.reason=='deadline_missed').sum()/n,
                        rejected_pct=100*(d.admitted==0).sum()/n,
                        raw_per_request=d.raw_attempts.mean(),
                        contention_wait_us=d.contention_wait_us.mean(),
                        stored_age_us=d.wait_total_us.mean(),
                        latency_delivered_us=d.loc[d.compliant==1,'delivery_latency_us'].mean()))
    per=pd.DataFrame(per)
    per.to_csv(output/'per_seed.csv',index=False)
    cols=['delivery_pct','admitted_pct','quality_fail_pct','swap_fail_pct','deadline_fail_pct','rejected_pct','raw_per_request','contention_wait_us','stored_age_us','latency_delivered_us']
    summ=[]
    for (t2,pol),d in per.groupby(['t2_ms','policy']):
        for metric in cols:
            a=d[metric].dropna().to_numpy();n=len(a)
            mean=float(a.mean()) if n else float('nan')
            half=float(student_t.ppf(.975,n-1)*a.std(ddof=1)/math.sqrt(n)) if n>1 else float('nan')
            summ.append(dict(t2_ms=t2,policy=pol,metric=metric,mean=mean,low=mean-half,high=mean+half,n_seeds=n))
    summ=pd.DataFrame(summ);summ.to_csv(output/'summary.csv',index=False)
    contrast=[]
    for (t2),d in per.groupby('t2_ms'):
        pt=d.pivot(index='seed',columns='policy',values='delivery_pct')
        for base,up in [('Static-EGR','Memory-EGR'),('Static-goodput','Memory-goodput'),('Static-EGR','Static-goodput'),('Memory-EGR','Memory-goodput')]:
            a=(pt[up]-pt[base]).dropna().to_numpy();n=len(a)
            half=float(student_t.ppf(.975,n-1)*a.std(ddof=1)/math.sqrt(n)) if n>1 else float('nan')
            contrast.append(dict(t2_ms=t2,baseline=base,comparison=up,difference_pp=float(a.mean()),low=float(a.mean()-half),high=float(a.mean()+half),n=n))
    cont=pd.DataFrame(contrast);cont.to_csv(output/'paired_contrasts.csv',index=False)
    (output/'config.json').write_text(json.dumps(dict(params=asdict(prm),model='matched, stochastic Werner-twirled reconstruction, not original CAFARA',sampling_unit='network seed',source='new independent execution, not previous study results'),indent=2))
    if load_sweep:
        loads=[]
        for rate in [1.4,15.0,60.0,120.0,240.0]:
            cfg=replace(prm,rate_per_ms=rate,t2_values=(.12,),seeds=min(5,prm.seeds),requests=min(50,prm.requests),forecast_samples=min(12,prm.forecast_samples))
            for k in range(cfg.seeds):
                for pol in POLICIES:
                    rr=pd.DataFrame(run_one(cfg,.12,k,pol,network_seed_offset=400000))
                    loads.append(dict(load_per_ms=rate,seed=k,policy=pol,delivery_pct=100*rr.compliant.mean(),reject_pct=100*(rr.admitted==0).mean(),contention_us=rr.contention_wait_us.mean()))
        pd.DataFrame(loads).to_csv(output/'load_sweep.csv',index=False)
    return raw,per,summ,cont


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=Path('results/data'))
    p.add_argument('--seeds',type=int,default=8)
    p.add_argument('--requests',type=int,default=75)
    p.add_argument('--forecast',type=int,default=24)
    p.add_argument('--loads',action='store_true')
    args=p.parse_args()
    cfg=Params(seeds=args.seeds,requests=args.requests,forecast_samples=args.forecast)
    raw,per,summ,contrasts=run_experiment(cfg,args.out,load_sweep=args.loads)
    print('records',len(raw));print(contrasts[(contrasts.baseline=='Static-EGR')&(contrasts.comparison=='Memory-EGR')].to_string(index=False))

if __name__=='__main__':main()
