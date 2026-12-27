"""Validation trajectories and paired contrasts for the fresh comparison."""
from pathlib import Path
import numpy as np
import json,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent
S=D.parent/'matched/tables'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'font.size':8,
    'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#78909c',
    'axes.labelcolor':'#193345','text.color':'#102a38','xtick.color':'#294254','ytick.color':'#294254'})
palette={'uniform':'#536783','fixed':'#ad5e06','warm':'#945487','random':'#3977b5','calibrated':'#00746c'}
series=list(csv.DictReader((S/'validation.csv').open(encoding='utf-8')))
def curve(t,m):
    rows=[r for r in series if r['task']==t and r['method']==m]
    assert len(rows)==12*8
    y=np.zeros((12,8))
    for r in rows:y[int(r['run']),int(r['budget'])//96-1]=int(r['best'])
    assert not (np.diff(y,axis=1)<0).any()
    return y.mean(axis=0)/32*100
fig,axes=plt.subplots(1,2,figsize=(6.7,2.48),sharey=True)
fig.subplots_adjust(left=.087,right=.969,top=.835,bottom=.302,wspace=.18)
for ax,(t,title) in zip(axes,[('peg','Side insertion'),('tool','Hook retrieval')]):
    ax.set_title(title,fontsize=9,weight='bold',loc='left',pad=6)
    ax.set_axisbelow(True)
    ax.grid(axis='y',lw=.5,color='#dde4ea')
    for (m,c),mark,style in zip(palette.items(),('s','','^','D','o'),('-','--','-.',':','-')):
        y=curve(t,m);x=np.arange(1,9)*96
        if m=='fixed':assert np.ptp(y)==0
        ax.plot(x,y,marker=mark,ms=3.3,ls=style,lw=1.6 if m=='calibrated' else 1.2,
                label=m.capitalize(),color=c,markeredgewidth=.3,markeredgecolor='white')
    ax.set(xlim=(75,795),xticks=[96,192,384,576,768],ylim=(-2,102),yticks=[0,25,50,75,100])
    ax.tick_params(length=2,pad=3)
axes[0].set_ylabel('Best validation success (%)')
fig.text(.52,.106,'Evaluations per search',ha='center')
fig.legend(*axes[0].get_legend_handles_labels(),ncol=5,frameon=False,loc='lower center',
           bbox_to_anchor=(.51,-.036),handlelength=2.4,handletextpad=.55,columnspacing=1.5)
fig.savefig(D/'same_start.pdf',metadata={'CreationDate':None})
plt.close(fig)
m=json.loads((S/'results.json').read_bytes())
methods='uniform guided relaxed free warm random pairs angles calibrated fixed'.split()
with (D/'same_rows.tex').open('w',encoding='utf8',newline='\n') as f:
    for k in methods:
        if k in ('warm','fixed'):print(r'\midrule',file=f)
        print(k.capitalize()+' & '+' & '.join(f"{100*m[t]['rates'][k]['mean']:.2f}" for t in ('peg','tool','mean'))+r' \\',file=f)
with (D/'effects_rows.tex').open('w',encoding='utf8',newline='\n') as f:
    for k in m['mean']['effects']:
        print(' $-$ '.join(x.capitalize() for x in k.split('-')),end='',file=f)
        for t in ('peg','tool','mean'):
            a=m[t]['effects'][k];l,h=a['interval']
            print(" & $%+.2f$ & $[%+.2f,%+.2f]$"%(a['pp'],l,h),file=f,end='')
        print(r' \\',file=f)
for t in ('peg','tool'):
    print(t,{k:[round(float(v),2) for v in curve(t,k)[[0,1,7]]] for k in palette})

