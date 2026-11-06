"""Output integrity: independently check expected records and figure exports."""
from __future__ import annotations
import argparse,json,math
from pathlib import Path
import pandas as pd
import numpy as np
from PIL import Image

p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--figures',type=Path,required=True);a=p.parse_args()
raw=pd.read_csv(a.data/'requests.csv');seed=pd.read_csv(a.data/'per_seed.csv');summary=pd.read_csv(a.data/'summary.csv');paired=pd.read_csv(a.data/'paired_contrasts.csv');load=pd.read_csv(a.data/'load_sweep.csv')
cfg=json.loads((a.data/'config.json').read_text())['params']
expected=cfg['seeds']*cfg['requests']*len(cfg['t2_values'])*4
assert len(raw)==expected,(len(raw),expected)
assert raw['policy'].nunique()==4 and raw.groupby(['t2_ms','policy','seed']).size().nunique()==1
assert (raw['compliant']<=raw['admitted']).all()
assert len(seed)==cfg['seeds']*len(cfg['t2_values'])*4
assert len(summary)==len(cfg['t2_values'])*4*10
assert len(paired)==len(cfg['t2_values'])*4
assert len(load)==100
fig_names=['Figure_1_Matched_Performance','Figure_2_Matched_Paired_Effects','Figure_3_Request_Outcomes','Figure_4_Contention_Load','Figure_5_Fidelity_REC_Quality','Figure_6_Physical_Quality']
for stem in fig_names:
    for suffix in ['.png','.svg','.pdf']:
        file=a.figures/(stem+suffix)
        assert file.is_file() and file.stat().st_size>1000,file
    with Image.open(a.figures/(stem+'.png')) as im:
        w,h=im.size
        assert w>=1400 and h>=900,(stem,im.size)
        assert (np.array(im.convert('RGB'))<240).mean()>.003,stem
print(json.dumps({'status':'PASS','request_records':len(raw),'per_seed_rows':len(seed),'summary_rows':len(summary),'paired_rows':len(paired),'load_rows':len(load),'verified_figures':len(fig_names),'formats_per_figure':['png','svg','pdf']},indent=2))
