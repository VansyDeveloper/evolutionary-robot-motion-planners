"""Rebuild English figures and numeric TeX from the audited tables. Run from the project root."""
import argparse,csv,json
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
import numpy as np
from collections import Counter

root=Path('paper')
mpl.rcParams.update({'pdf.fonttype':42,'ps.fonttype':42,'font.family':'DejaVu Sans',
              'font.size':9,'axes.spines.top':False,'axes.spines.right':False,
              'axes.spines.left':False,'axes.edgecolor':'#A9BAC2','text.color':'#122F41',
              'axes.labelcolor':'#233F4F','xtick.color':'#3A5565','ytick.color':'#3A5565'})
ink='#132F40'
grey='#516D7A'
teal='#007765'
orange='#B7491A'
tasks=['peg','tool','poke']
methods=['uniform','guided','paired','calibrated']
labels=['Insertion','Hook','Push']
colors=[orange,'#725B9F','#3C77AD',teal]
books=[*tasks,'macro']
def pdf(fig,name):
    fig.savefig(root/(name+'.pdf'),bbox_inches='tight',pad_inches=.05,
                metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)
def tex(name,lines):
    (root/(name+'.tex')).write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
def overview():
    fig,ax=plt.subplots(figsize=(7.1,1.97))
    ax.set(xlim=(0,100),ylim=(0,100))
    ax.axis('off')
    def word(x,y,v,size=9,c=ink,bold=False,align='left',mono=False):
        ax.text(x,y,v,fontsize=size,ha=align,va='center',color=c,weight='bold' if bold else 'normal',
                family='DejaVu Sans Mono' if mono else 'DejaVu Sans')
    def arrow(a,b):
        ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=12,color=grey,lw=1))
    word(0,93,'1    Retain the elite',9.6,ink,True)
    word(32,93,'2    Probe contact offsets',9.6,ink,True)
    word(77,93,'3    Score and select',9.6,ink,True)
    word(0,73,'Eligible parent',8.7,grey)
    word(0,59,'ASC  …  P  …  F',10,ink,True,mono=True)
    word(0,38,'Direct approach',8.7,grey)
    word(0,26,'and a pause',8.7,grey)
    word(0,10,'A S C P W F',10,teal,True,mono=True)
    arrow((23,48),(30,48))
    word(32,73,'Coordinate',8.3,grey)
    for x,s in [(53,'Lower'),(61,'Base'),(69,'Upper')]:word(x,73,s,8.0,teal if x==61 else grey,True,'center')
    for y,name,triplet in [(56,'Lateral',(0,1,2)),(40,'Vertical',(3,4,5)),(24,'Grasp',(4,7,10))]:
        word(32,y,name,8.8)
        for k,value in enumerate(triplet):
            word(53+k*8,y,str(value),9.2,teal if k==1 else ink,k==1,'center',True)
    word(32,5,'Offsets in mm, one change at a time',8.2,grey)
    arrow((72,48),(76,48))
    word(78,61,'8 programs',10,teal,True)
    word(78,47,'× 8 scenes',10,teal,True)
    word(78,27,'Winner on 32',8.7)
    word(78,14,'validation scenes',8.7)
    pdf(fig,'method')

def outcomes(r,a,p,c):
    v=r['results']
    d=v['macro']['differences']
    num=lambda x,k=2:f'{100*x:.{k}f}'
    sign=lambda x,k=2:f'{100*x:+.{k}f}'
    def s(x):return '$'+sign(x)+'$'
    def ci(x):return '$['+sign(x['lo'])+', '+sign(x['hi'])+']$'
    def value(x):return f'{x:,}'.replace(',',r'\,')
    line=r' \\'
    rows=[]
    for m in methods+['fixed','reset']:
        if m=='fixed':rows.append(r'\midrule')
        def item(key):
            x=num(v[key]['rates'][m]['mean'])
            return r'\textbf{'+x+'}' if m=='calibrated' else x
        rows.append(' & '.join([m.title()]+[item(k) for k in books])+line)
    tex('rates',rows)
    rows=[]
    for m,z in d.items():
        cirow=z.get('adjusted',z)
        if m=='reset':rows.append(r'\midrule')
        rows.append(' & '.join([m.title(),s(z['mean']),ci(cirow)])+line)
    tex('contrasts',rows)
    rows=[]
    for key,label in zip(books,labels+['Average']):
        if key=='macro':rows.append(r'\midrule')
        for k,m in enumerate(methods[:-1]):
            z=v[key]['differences'][m]
            rows.append(' & '.join([label if k==0 else '',m.title(),s(z['mean']),ci(z),str(z['wins']),
                     str(z['ties']),str(z['losses']),s(z['leave_min']),s(z['leave_max'])])+line)
    tex('detail',rows)
    rows=[]
    for j,t in enumerate(tasks):
        if j:rows.append(r'\midrule')
        for k,m in enumerate(methods):
            pp=[x for x in p if x['method']==m and x['task']==t]
            assert len(pp)==24
            cnt=lambda field:sum(int(x[field]) for x in pp)
            fields=['strict','native','vision_error','ik_flag','missing_stroke','direct','at_limit','unstarted']
            rows.append(' & '.join([labels[j] if k==0 else '',m.title(),*[str(cnt(f)) for f in fields]])+line)
    tex('trace',rows)
    values={}
    for m,r0 in v['macro']['rates'].items():values[m.title()+'Rate']=num(r0['mean'])
    for m,r0 in d.items():
        key=m.title()
        values[key+'Gain']=s(r0['mean'])
        values[key+'Interval']=ci(r0.get('adjusted',r0))
        values[key+'Min']=s(r0['leave_min'])
        values[key+'Max']=s(r0['leave_max'])
    for t,name in zip(tasks,labels):
        z=v[t]['differences']['uniform']
        values[name+'Gain']=s(z['mean'])
        values[name+'Interval']=ci(z)
    for k,j in [('Physical','physical_study'),('SearchCalls','physical_search'),('Reused','search_hits')]:
        values[k]=value(a['counts'][j])
    for k,j in [('PromptCount','prompt_tokens'),('CompletionCount','completion_tokens')]:
        values[k]=value(a['shared_bank'][j])
    values['ModelMinutes']=f"{a['shared_bank']['seconds']/60:.1f}"
    for key,val in a['worker_seconds'].items():
        values[key.replace('_','').title()+'Hours']=f'{val/3600:.2f}'
    extra=Path('experiment/tables/cache_audit.json')
    if extra.exists():
        checked=json.loads(extra.read_text(encoding='utf-8'))
        assert checked['repeated_calls']==a['counts']['search_hits'] and not checked['field_mismatches']
        assert checked['total_physical_excluding_pilots_and_media']==313344
        values['AuditHours']=f"{checked['seconds']/3600:.2f}"
    values['FixedCopies']=str(len(set(tuple(x[k] for k in ('task','ops','y','z','grasp','lift','slow'))
                                        for x in p if x['method']=='fixed')))
    for m in methods:
        v0=[float(x['best']) for x in c if x['method']==m and int(x['generation'])==8]
        assert len(v0)==72
        values[m.title()+'Validation']=num(np.mean(v0))
    tex('values',['\\newcommand{\\'+k+'}{'+s0+'}' for k,s0 in values.items()])

def plot_curves(c):
    fig,axs=plt.subplots(1,3,figsize=(7.1,2.52),sharey=True)
    x=np.arange(1,9)*96
    for j,(t,ax) in enumerate(zip(tasks,axs)):
        for k,m in enumerate(methods):
            rows=[r for r in c if r['task']==t and r['method']==m]
            y=[100*np.mean([float(r['best']) for r in rows if int(r['charged'])==s]) for s in x]
            ax.plot(x,y,label=m.title(),lw=2 if k==3 else 1.4,color=colors[k],ls=['-','--',':','-'][k],
                    marker=['o','s','^','D'][k],ms=2.7,zorder=5 if k==3 else 2)
        ax.set_title(labels[j],fontsize=10,color=ink,weight='bold')
        ax.set(ylim=(-2,104),xticks=[96,288,480,672],yticks=np.arange(0,101,25))
        ax.tick_params(axis='both',labelsize=8,length=0)
        ax.grid(axis='y',color='#DDE6EB',lw=.6,zorder=0)
    axs[0].set_ylabel('Best validation success (%)')
    fig.supxlabel('Charged evaluations per search',y=.075,fontsize=9)
    fig.legend(*axs[0].get_legend_handles_labels(),ncol=4,loc='lower center',
               frameon=False,fontsize=8.6,bbox_to_anchor=(.5,-.116))
    fig.subplots_adjust(bottom=.27,wspace=.12,top=.88)
    pdf(fig,'curves')

def paired(p):
    fig,axs=plt.subplots(1,3,figsize=(7.1,3.8),sharey=True)
    for j,(t,ax) in enumerate(zip(tasks,axs)):
        series={}
        for m in ('calibrated','uniform'):
            series[m]=np.array([100*int(r['strict'])/128 for r in p if r['task']==t and r['method']==m])
        y=np.arange(24)
        ax.hlines(y,series['uniform'],series['calibrated'],lw=1.1,color='#A1B5BF')
        ax.scatter(series['uniform'],y,s=17,label='Uniform',edgecolor=orange,facecolor='white',linewidths=1.1,zorder=3)
        ax.scatter(series['calibrated'],y,s=8,label='Calibrated',color=teal,zorder=4)
        ax.set_title(labels[j],weight='bold',fontsize=10)
        ax.set(xlim=(-2,103),xticks=(0,25,50,75,100),ylim=(23.8,-1),yticks=range(0,24,2))
        ax.tick_params(axis='both',labelsize=8,length=0)
        ax.grid(axis='x',lw=.55,color='#D8E5EC')
    axs[0].set_ylabel('Matched trial (zero-based)')
    fig.supxlabel('Held-out success (%)',fontsize=9,y=.064)
    fig.legend(*axs[0].get_legend_handles_labels(),ncol=2,loc='lower center',frameon=False,bbox_to_anchor=(.5,-.042))
    fig.subplots_adjust(bottom=.17,wspace=.14,top=.91)
    pdf(fig,'paired')

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--overview',action='store_true')
    opt=a.parse_args()
    overview()
    if opt.overview:return
    folder=Path('experiment/tables')
    def js(name):return json.loads((folder/(name+'.json')).read_text(encoding='utf-8'))
    def data(name):return list(csv.DictReader((folder/(name+'.csv')).read_text(encoding='utf-8').splitlines()))
    r=js('results')
    assert r['draws']==20000 and js('audit')['counts']['replay_mismatches']==0
    p,c=data('programs'),data('curves')
    outcomes(r,js('audit'),p,c)
    plot_curves(c)
    paired(p)
if __name__=='__main__':main()
