import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import pandas as pd
from dataclasses import replace
from matched_event_model import (Params,run_one,generate_link_pair,purified_state,
    expected_raw_and_time,state_quality,POLICIES,run_experiment)
from legacy_physics_reference import bbpssw_one_round
from independent_density_oracle import validate_samples


def test_density_matrix_oracle():
    v=validate_samples()
    assert v['max_phase_channel_density_error']<1e-13
    assert v['max_two_link_swapping_density_error']<1e-13


def test_ideal_limit_fidelity_and_rec():
    f,c=state_quality(1.0,np.array([0.,0.,0.]),float('inf'))
    assert abs(f-1.)<1e-12 and abs(c-1.)<1e-12


def test_long_memory_exact_control_EGR():
    p=Params(requests=30,nodes=10,forecast_samples=8)
    a=pd.DataFrame(run_one(p,float('inf'),0,'Static-EGR'))
    b=pd.DataFrame(run_one(p,float('inf'),0,'Memory-EGR'))
    assert (a[['admitted','compliant','reason','M','raw_attempts']].fillna(-1).to_numpy()==b[['admitted','compliant','reason','M','raw_attempts']].fillna(-1).to_numpy()).all()


def test_long_memory_exact_control_goodput():
    p=Params(requests=20,nodes=10,forecast_samples=8)
    a=pd.DataFrame(run_one(p,float('inf'),0,'Static-goodput'))
    b=pd.DataFrame(run_one(p,float('inf'),0,'Memory-goodput'))
    assert (a[['admitted','compliant','reason','M','raw_attempts']].fillna(-1).to_numpy()==b[['admitted','compliant','reason','M','raw_attempts']].fillna(-1).to_numpy()).all()


def test_stochastic_generation_reproducible():
    p=0.72
    _,s=purified_state(.96,2)
    a=generate_link_pair(np.random.default_rng(42),p,15.0,s,5.)
    b=generate_link_pair(np.random.default_rng(42),p,15.0,s,5.)
    assert a==b
    assert a[1]>=4


def test_purification_recurrence_and_resources():
    f,p=bbpssw_one_round(.92)
    assert f>.92 and 0<p<1
    ff,prob=purified_state(.92,2)
    raw,time=expected_raw_and_time(prob,12.,5.)
    assert raw>4 and time>=12*raw


def test_conservation():
    p=Params(requests=20,nodes=10,forecast_samples=8)
    d=pd.DataFrame(run_one(p,.12,0,'Static-EGR'))
    assert len(d)==20
    assert d.reason.isin(['no_feasible_path','quality_compliant','quality_failed','swapping_failed','deadline_missed']).all()
    assert (d.compliant<=d.admitted).all()
    assert ((d.compliant==1)==(d.reason=='quality_compliant')).all()
    assert ((d.raw_attempts==0)==(d.admitted==0)).all()
    assert (d.delivery_latency_us.dropna()>=0).all()


def test_external_load_changes_rejection():
    p=Params(requests=80,forecast_samples=8,max_edge_queue=1)
    d1=pd.DataFrame(run_one(replace(p,rate_per_ms=.1),.12,0,'Static-EGR'))
    d2=pd.DataFrame(run_one(replace(p,rate_per_ms=30.),.12,0,'Static-EGR'))
    assert (d2.admitted==0).sum() >= (d1.admitted==0).sum()


def test_end_to_end_summary(tmp_path):
    p=Params(seeds=2,requests=12,nodes=10,forecast_samples=8,t2_values=(.12,float('inf')))
    raw,per,summary,cont=run_experiment(p,tmp_path)
    assert len(raw)==2*12*2*len(POLICIES)
    assert len(cont)==2*4
    assert set(per.n)=={12}
    assert (raw.raw_attempts>=0).all()
    assert (per.delivery_pct.between(0,100)).all()
