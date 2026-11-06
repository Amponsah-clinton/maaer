"""Six reproducible journal-style figures from the NEW stochastic matched study.
No image-generation, no illustrative curves. All values read from raw CSV files.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from scipy.stats import t as student_t

ORDER=['Static-EGR','Memory-EGR','Static-goodput','Memory-goodput']
COLORS={'Static-EGR':'#1f77b4','Memory-EGR':'#d95f02','Static-goodput':'#777777','Memory-goodput':'#11835b'}
MARKERS={'Static-EGR':'o','Memory-EGR':'s','Static-goodput':'D','Memory-goodput':'^'}
LINES={'Static-EGR':'--','Memory-EGR':'-','Static-goodput':':','Memory-goodput':'-'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9.0,'axes.titlesize':10,
 'axes.labelsize':9,'legend.fontsize':8,'xtick.labelsize':8,'ytick.labelsize':8,
 'axes.linewidth':.85,'lines.linewidth':1.4,'pdf.fonttype':42,'ps.fonttype':42,
 'savefig.facecolor':'white','figure.facecolor':'white','axes.facecolor':'white','svg.fonttype':'none'})


def axes_style(ax, x_grid=False):
    ax.spines[['top','right']].set_visible(False)
    ax.tick_params(direction='out',length=3,width=.8)
    ax.set_axisbelow(True)
    ax.grid(axis='both' if x_grid else 'y',color='#d2d5d8',alpha=.6,linewidth=.55)

def export(fig,folder,name):
    folder.mkdir(parents=True,exist_ok=True)
    for ext in ['png','svg','pdf']:
        fig.savefig(folder/f'{name}.{ext}',dpi=400,facecolor='white',bbox_inches='tight',pad_inches=.09)
    plt.close(fig)


def xvals(d):
    v=sorted(d['t2_ms'].unique());return v, np.arange(len(v)),[r'$\infty$' if np.isinf(t) else f'{t:g}' for t in v]


def plot_line_summary(ax,summ,metric,showylabel,title,lim0=False):
    v,xx,labs=xvals(summ)
    for pol in ORDER:
        d=summ[(summ.metric==metric)&(summ.policy==pol)].set_index('t2_ms').reindex(v)
        y=d['mean'].to_numpy(float); low=d['low'].to_numpy(float); high=d['high'].to_numpy(float)
        err=np.array([y-low,high-y]);err=np.maximum(0,err)
        ax.errorbar(xx,y,yerr=err,color=COLORS[pol],marker=MARKERS[pol],linestyle=LINES[pol],
                    linewidth=1.35,markersize=3.8,capsize=1.7,elinewidth=.85,label=pol)
    ax.set_title(title,loc='left',pad=8)
    ax.set_xticks(xx,labs);ax.set_xlabel('Quantum-memory coherence time, $T_2$ (ms)')
    ax.set_ylabel(showylabel)
    if lim0:ax.set_ylim(bottom=0)
    axes_style(ax)


def fig_one(summ,out):
    fig,axs=plt.subplots(2,2,figsize=(10.4,7.5),layout='constrained')
    for ax,(metric,ttl,ylabel,lim0) in zip(axs.flat,[
       ('delivery_pct','(a) Quality-compliant delivery','Requests delivered (%)',True),
       ('admitted_pct','(b) Request admission','Requests admitted (%)',True),
       ('quality_fail_pct','(c) Quality failures','Offered requests failing quality (%)',True),
       ('raw_per_request','(d) Raw Bell-pair generation attempts','Attempts per offered request',True)]):
        plot_line_summary(ax,summ,metric,ylabel,ttl,lim0)
    hh,ll=axs[0,0].get_legend_handles_labels()
    fig.legend(hh,ll,loc='outside upper center',ncol=4,frameon=False)
    export(fig,out,'Figure_1_Matched_Performance')


def fig_two(contr,out):
    fig,axs=plt.subplots(1,2,figsize=(10.5,4),layout='constrained',sharey=True)
    for ax,(base,up,ttl,colour,marker) in zip(axs,[
       ('Static-EGR','Memory-EGR','(a) Minimum-feasible-M / EGR',COLORS['Memory-EGR'],'s'),
       ('Static-goodput','Memory-goodput','(b) Goodput objective',COLORS['Memory-goodput'],'^')]):
        d=contr[(contr.baseline==base)&(contr.comparison==up)].sort_values('t2_ms')
        xx=np.arange(len(d)); y=d.difference_pp.to_numpy(float)
        err=[np.maximum(0,y-d.low.to_numpy(float)),np.maximum(0,d.high.to_numpy(float)-y)]
        ax.errorbar(xx,y,yerr=err,color=colour,marker=marker,linestyle='-',
                    linewidth=1.6,markersize=4,capsize=2.5,elinewidth=1)
        ax.axhline(0,color='#343434',linewidth=.85)
        ax.set_xticks(xx,[r'$\infty$' if np.isinf(t) else f'{t:g}' for t in d.t2_ms])
        ax.set_title(ttl,loc='left',pad=10)
        ax.set_xlabel('Quantum-memory coherence time, $T_2$ (ms)')
        axes_style(ax)
    axs[0].set_ylabel('Paired delivery difference (percentage points)')
    export(fig,out,'Figure_2_Matched_Paired_Effects')


def fig_three(raw,out):
    ttl=[.06,.12,.24,.48]
    fig,axes=plt.subplots(2,2,figsize=(10,7.3),layout='constrained',sharey=True)
    c={'quality_compliant':'#438874','quality_failed':'#c57a57','swapping_failed':'#93989e','deadline_missed':'#bb6677','no_feasible_path':'#dadde1'}
    labs={'quality_compliant':'Quality compliant','quality_failed':'Quality failed','swapping_failed':'Swapping failed','deadline_missed':'Deadline missed','no_feasible_path':'Not admitted'}
    keys=list(c)
    for idx,t in enumerate(ttl):
        ax=axes.flat[idx]
        d=raw[raw.t2_ms==t];x=np.arange(len(ORDER));bottom=np.zeros(len(ORDER))
        for k in keys:
            arr=np.array([100*np.mean(d[d.policy==pol].reason==k) for pol in ORDER])
            ax.bar(x,arr,bottom=bottom,color=c[k],width=.65,linewidth=.35,edgecolor='white',label=labs[k]);bottom+=arr
        ax.set_title(f'({chr(97+idx)}) $T_2={t:g}$ ms',loc='left',pad=8)
        ax.set_xticks(x,['S-EGR','M-EGR','S-GP','M-GP']);ax.set_ylim(0,100)
        axes_style(ax)
    fig.supylabel('Share of offered requests (%)')
    hh,ll=axes.flat[0].get_legend_handles_labels()
    fig.legend(hh,ll,loc='outside upper center',ncol=3,frameon=False)
    export(fig,out,'Figure_3_Request_Outcomes')


def fig_four(load,out):
    fig,axs=plt.subplots(1,3,figsize=(12,3.7),layout='constrained')
    metrics=[('delivery_pct','(a) Quality-compliant delivery','Delivered (%)'),
             ('reject_pct','(b) Admission rejection','Rejected (%)'),
             ('contention_us','(c) Queuing due to link contention',r'Mean channel waiting ($\mu$s)')]
    for ax,(metric,title,ylabel) in zip(axs,metrics):
        for pol in ORDER:
            d=load[load.policy==pol].groupby('load_per_ms')[metric]
            x=np.array(sorted(d.groups.keys()),float)
            per=np.array([d.get_group(z).to_numpy(float) for z in x])
            mean=per.mean(axis=1)
            err=student_t.ppf(.975,per.shape[1]-1)*per.std(axis=1,ddof=1)/np.sqrt(per.shape[1])
            ax.errorbar(x,mean,yerr=err,linestyle=LINES[pol],marker=MARKERS[pol],
                        linewidth=1.4,capsize=1.8,color=COLORS[pol],markersize=3.7,label=pol)
        ax.set_title(title,loc='left',pad=9)
        ax.set_xlabel('Offered requests per ms')
        ax.set_ylabel(ylabel);ax.set_xticks([1.4,60,120,240]);ax.set_ylim(bottom=0);axes_style(ax)
    hh,ll=axs[0].get_legend_handles_labels()
    fig.legend(hh,ll,loc='outside upper center',ncol=4,frameon=False)
    export(fig,out,'Figure_4_Contention_Load')


def fig_five(raw,out):
    d=raw[(raw.t2_ms==.12)&(raw.swap_success==1)].copy()
    fig,axs=plt.subplots(2,2,figsize=(9.5,7.5),layout='constrained',sharex=True,sharey=True)
    for idx,pol in enumerate(ORDER):
        ax=axs.flat[idx]; p=d[d.policy==pol]
        rej=p[p.compliant==0];ok=p[p.compliant==1]
        ax.scatter(rej.observed_fidelity,rej.observed_REC,s=10,alpha=.32,c='#c57a57',label='Quality failing')
        ax.scatter(ok.observed_fidelity,ok.observed_REC,s=10,alpha=.32,c='#438874',label='Quality compliant')
        ax.axvline(.78,color='0.35',lw=.8,linestyle='--')
        ax.axhline(.60,color='0.35',lw=.8,linestyle='--')
        ax.set_title(f'({chr(97+idx)}) {pol} (n={len(p)})',loc='left',pad=7)
        axes_style(ax)
    fig.supxlabel('Delivered-state fidelity, $F$')
    fig.supylabel(r'Delivered-state relative entropy of coherence, $C_{\mathrm{rel}}$')
    hh,ll=axs.flat[0].get_legend_handles_labels()
    fig.legend(hh,ll,loc='outside upper center',frameon=False,ncol=2)
    export(fig,out,'Figure_5_Fidelity_REC_Quality')


def fig_six(raw,out):
    d=raw[raw.swap_success==1]
    fig,axs=plt.subplots(1,2,figsize=(10.3,4),layout='constrained')
    for ax,(metric,title,ylabel) in zip(axs,[
         ('observed_fidelity','(a) Measured final fidelity','Fidelity among swap-success states'),
         ('observed_REC','(b) Measured final REC','REC among swap-success states')]):
        for pol in ORDER:
            grp=d[d.policy==pol].groupby(['t2_ms','seed'])[metric].mean().reset_index()
            x,xx,labs=xvals(grp)
            arr=np.array([grp[grp.t2_ms==t].groupby('seed')[metric].mean().dropna().to_numpy(float) for t in x])
            y=np.array([np.mean(a) if len(a) else np.nan for a in arr])
            err=np.array([student_t.ppf(.975,len(a)-1)*np.std(a,ddof=1)/np.sqrt(len(a)) if len(a)>1 else np.nan for a in arr])
            ax.errorbar(xx,y,yerr=err,marker=MARKERS[pol],linestyle=LINES[pol],color=COLORS[pol],linewidth=1.4,markersize=3.8,capsize=2,label=pol)
        ax.set_title(title,loc='left',pad=8);ax.set_xticks(xx,labs)
        ax.set_xlabel('Quantum-memory coherence time, $T_2$ (ms)');ax.set_ylabel(ylabel);axes_style(ax)
    hh,ll=axs[0].get_legend_handles_labels()
    fig.legend(hh,ll,loc='outside upper center',ncol=4,frameon=False)
    export(fig,out,'Figure_6_Physical_Quality')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,default=Path('results/data'))
    p.add_argument('--output',type=Path,default=Path('results/figures'))
    args=p.parse_args()
    raw=pd.read_csv(args.data/'requests.csv'); per=pd.read_csv(args.data/'per_seed.csv')
    summary=pd.read_csv(args.data/'summary.csv'); contr=pd.read_csv(args.data/'paired_contrasts.csv')
    load=pd.read_csv(args.data/'load_sweep.csv')
    fig_one(summary,args.output);fig_two(contr,args.output);fig_three(raw,args.output)
    fig_four(load,args.output);fig_five(raw,args.output);fig_six(raw,args.output)
    print('Rendered six figures to',args.output)

if __name__=='__main__':main()
