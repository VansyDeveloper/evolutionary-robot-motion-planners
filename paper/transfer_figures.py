"""Generate the fourth-task figure and tables from the checkable outcome files."""
from pathlib import Path
import json,math,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
D=Path(__file__).resolve().parent
T=D.parent/'transfer'/'tables'
def output(f,s):(D/f).write_text(s.strip()+'\n',encoding='utf8',newline='\n')
def interval(p):
    l,h=p['interval']
    return f"${p['pp']:+.2f}$ & $[{l:+.2f},{h:+.2f}]$"
def draw():
    r=json.loads((T/'results.json').read_bytes())
    d=json.loads((T/'inspection.json').read_bytes())
    a=r['contrasts']
    n=r['cells']
    names=['library','cold','span']
    lines=[]
    for i,g in enumerate([20,40,60,80]):
        lines.append(' & '.join([str(g),*[f"{100*r['curves'][k][i]/n:.2f}" for k in names],interval(a['library-cold'][str(g)])])+r'\\')
    lines.append(r'\midrule')
    lines.append(' & '.join(['Mean',*[f"{100*sum(r['curves'][k])/(4*n):.2f}" for k in names],interval(a['library-cold']['average'])])+r'\\')
    output('connector_rows.tex','\n'.join(lines))
    lines=[]
    for k,off,name in [('library','off','Selected Library'),('single','fixedoff','Fixed lift and carry')]:
        p=a['feedback' if k=='library' else 'fixed_feedback']
        f=r['final']
        lines.append(' & '.join([name,*[f"{f[x]['success']:,}/{f[x]['n']:,}" for x in [k,off]],interval(p)])+r'\\')
    output('adjustment_rows.tex','\n'.join(lines))
    rows=list(csv.DictReader((T/'test.csv').open(encoding='utf8')))
    assert len(rows)==20160
    teal='#007568';orange='#AC511B';navy='#102D3A'
    plt.rcParams.update({'font.size':10,'axes.spines.right':False,'axes.spines.top':False,
                         'axes.edgecolor':'#ADBBC0','text.color':navy,'axes.labelcolor':navy,
                         'xtick.color':navy,'ytick.color':navy,'pdf.fonttype':42})
    fig,(ax,bx)=plt.subplots(1,2,figsize=(8.9,3.02),layout='constrained',width_ratios=[1,1.45])
    obs=[v for v in d['cases'] if v['estimate_mm'] is not None]
    x=[v['actual_mm'] for v in obs];y=[v['estimate_mm'] for v in obs]
    lim=math.ceil(2*max(np.abs(x+y)))/2
    ax.set_xlim(-lim,lim);ax.set_ylim(-lim,lim)
    ax.axhline(0,c='#DDE3E5',lw=.8);ax.axvline(0,c='#DDE3E5',lw=.8)
    ax.plot([-lim,lim],[-lim,lim],c='#8CA3A6',lw=1,ls='--')
    ax.scatter(x,y,c=teal,s=24,alpha=.77,linewidth=.4,edgecolors='white',zorder=3)
    ax.set_xlabel('Simulator reference (mm)');ax.set_ylabel('Estimated offset (mm)')
    ax.set_title('Blade offset at approach',loc='left',fontweight='bold',fontsize=11,pad=9)
    g=[20,40,60,80]
    for k,c,m in zip(names,[teal,orange,navy],['o','D','^']):
        rates=100*np.array(r['curves'][k])/n
        bx.plot(g,rates,c=c,marker=m,label=k.title(),lw=1.8,ms=6,markeredgecolor='white',markeredgewidth=.55)
    rates=100*np.array([r['curves'][k] for k in names])/n
    bx.set_xlim(17,83);bx.set_xticks(g)
    bx.set_ylim(math.floor(rates.min())-1,math.ceil(rates.max())+1.65)
    bx.grid(axis='y',alpha=.22);bx.set_xlabel('Evaluations per method');bx.set_ylabel('Test success (%)')
    bx.set_title('Three initial populations',loc='left',fontweight='bold',fontsize=11,pad=9)
    bx.legend(loc='upper center',frameon=False,ncol=3,fontsize=9,columnspacing=1,handlelength=1.45,borderpad=.25)
    fig.savefig(D/'connector.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)
if __name__=='__main__':draw()
