"""Vector plate for the search protocol. Run from the paper directory."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
matplotlib.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'font.size':7.8})
ink='#142c3d';green='#006c69';rust='#ae481a';grey='#395266'
fig=plt.figure(figsize=(6.75,1.92))
a=fig.add_axes([0,0,1,1],xlim=(0,486),ylim=(0,138));a.axis('off')
def txt(x,y,s,c=ink,b=False,z=7.8):
    a.text(x,y,s,ha='left',va='center',color=c,size=z,weight='bold' if b else 'normal')
def arrow(x,y,u,v,c=grey):
    a.add_patch(FancyArrowPatch((x,y),(u,v),lw=1,color=c,mutation_scale=9,shrinkA=0,shrinkB=0,arrowstyle='-|>'))
def line(x,y,u,v,c=grey):
    a.plot([x,u],[y,v],c=c,lw=.9)
def unit(x,y,title,one,two,c=ink):
    txt(x,y,title,c,True,8.7);txt(x,y-13,one,grey);txt(x,y-24,two,grey)
unit(3,126,'Program bank','Eight proposals','from Qwen',green)
unit(115,126,'Controller','RGB-D and encoders','Targets and joint drives')
unit(248,126,'Simulator','ManiSkill3 physics','Eight shared scenes')
unit(376,126,'Evaluator','Terminal outcome','Progress and ticks',rust)
arrow(80,114,108,114);arrow(220,114,241,114);arrow(341,114,369,114)
line(460,91,460,78,rust);line(460,78,37,78,rust);arrow(37,78,37,94,rust)
txt(87,85,'Training feedback',rust,True,7.4)
txt(174,85,'Retain one leader and generate seven edits per round.',rust,False,7.4)
line(0,66,486,66,'#c8d7de')
unit(3,52,'Validation','Each generation winner','on 32 fixed scenes',green)
unit(159,52,'Selection','Keep the best program','by validation rank',green)
unit(315,52,'Held-out test','Lock all programs before running','128 new scenes per task',green)
arrow(116,40,151,40,green);arrow(270,40,307,40,green)
txt(3,9,'Per search',ink,True)
txt(67,9,'8 generations × (8 programs × 8 training scenes + 32 validation scenes) = 768 evaluations',ink)
fig.savefig(Path(__file__).with_name('pipeline.pdf'),metadata={'Title':'Motion program selection and test','CreationDate':None})

