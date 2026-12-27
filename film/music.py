"""Instrumental score for the 120 second Panda demonstration.
96 BPM, 48 bars, 48 kHz stereo. Original oscillators and envelopes only.
"""
import numpy as np
import sys,wave
from pathlib import Path
N=48000
rnd=np.random.default_rng(1517)
beat=.625
bus=np.zeros((N*120,2),dtype=np.float32)
pi=np.pi

def place(at,x,pan=0):
    a=round(at*N);b=min(a+len(x),len(bus))
    if a>=b:return
    bus[a:b,0]+=x[:b-a]*np.sqrt((1-pan)*.5)
    bus[a:b,1]+=x[:b-a]*np.sqrt((1+pan)*.5)
def time(d):return np.arange(int(N*d))/N
def hz(m):return 440*2**((m-69)/12)
def wavelet(m,at,level=.14,pan=0,d=1.65):
    t=time(d);w=2*pi*hz(m)*t
    sig=np.sin(w+.42*np.sin(2*w)*np.exp(-7*t))+.24*np.sin(2.004*w)*np.exp(-2.8*t)+.07*np.sin(3*w)*np.exp(-6*t)
    env=(1-np.exp(-300*t))*np.exp(-4.3*t/d)*np.minimum(1,12*(d-t))
    x=level*sig*env
    place(at,x,pan);place(at+beat*.75,x*.18,-pan)
    place(at+beat*1.5,x*.061,pan)
def pad(m,at,level,pan):
    t=time(4.5);w=2*pi*hz(m)*t
    env=np.sin(.5*pi*np.minimum(1,t/.62))**2*np.minimum(1,(4.5-t)/2)**1.5
    place(at,(np.sin(w)+.23*np.sin(2*w)+.22*np.sin(w*1.005))*env*level,pan)
def low(m,at,level,d=1.62):
    t=time(d);w=2*pi*hz(m)*t
    place(at,(np.sin(w)+.15*np.sin(2*w))*level*(1-np.exp(-55*t))*np.exp(-1.3*t/d)*np.minimum(1,5*(d-t)))
def hit(at,level=.35):
    t=time(.38)
    place(at,np.sin(2*pi*(48*t+2.35*(1-np.exp(-37*t))))*level*np.exp(-15*t)*np.minimum(1,t*480))
def glass(at,level,pan):
    t=time(.12);n=rnd.standard_normal(len(t))
    x=(n-np.roll(n,1))*.31+np.sin(2*pi*3100*t)*.22
    place(at,level*x*np.exp(-42*t)*np.minimum(1,780*t),pan)
def rise(at):
    t=time(1.2);n=rnd.standard_normal(len(t))
    s=np.convolve(n,np.hanning(24)/24,'same')
    place(at-1.2, .19*s*np.sin(.5*pi*t/1.2)**4*np.minimum(1,14*(1.2-t)),.12)
chords=[(38,[50,57,60,65,69,76]),(34,[53,57,62,65,69,72]),(41,[53,57,60,64,69,72]),(36,[52,55,62,67,72,76]),
        (38,[50,57,62,65,69,76]),(34,[53,57,60,65,69,74]),(43,[50,55,58,65,70,74]),(36,[52,55,60,62,67,76])]
melody=[(0,81),(1.5,79),(2,76),(3.5,77),(5,74),(7,72),(8,76),(10.5,77),(12,72),(14.5,67)]
for b in range(48):
    a=b*4*beat
    root,notes=chords[(b if b<46 else 0)%8]
    calm=b in (4,5,10,11,17,18,24,25,39,40,46,47)
    for k,m in enumerate(notes[:5]):
        pad(m,a,.036 if k<4 else .022,(-1)**k*(.2+.13*k))
    if b<47:
        low(root,a,.21,2.4 if calm else 1.65)
        if not calm:low(root+12,a+3*beat,.075,.55)
    if b<46:
        seq=[1,2,4,3,1,2,5,4] if b%2==0 else [1,3,4,3,0,2,3,1]
        for j,k in enumerate(seq):
            if (calm or b<2) and j not in (0,3,6):continue
            if j==7 and b%2:continue
            wavelet(notes[k],a+beat*j/2,([.108,.049,.081,.063][j%4])*(.9 if b<26 else 1.15),(-1)**j*.32)
    if b>0 and b<46 and not calm:
        for i in [0,2] if b<26 else [0,1.5,2.75]:
            hit(a+i*beat,.235 if b<26 else .30)
        for k in range(4):glass(a+(k+.5)*beat,.024 if k%2 else .036,(-1)**k*.26)
    if b in (0,12,26,34,40):
        for j,m in melody:wavelet(m,a+beat*j,.09 if b!=26 else .118,.15,2.15)
for at in [10,25,35,45,55,65,77,89,100,115]:rise(at)
for at in [3.3,6.45,8.35,22.9,37.1,43,50,59,68.9,75,81.2,87.6,92.9,96.6,110]:
    glass(at,.115,.07);hit(at,.28)
for j,m in enumerate((50,57,62,65,69,76)):wavelet(m,115+j*.115,.105,(-1)**j*.4,3.8)
# Light stereo ambience, dry attacks kept distinct from the musical tail.
for ch in range(2):
    for delay,wet in ((.057,.091),(.117,.052),(.222,.039)):
        k=round(N*(delay+.011*ch))
        bus[k:,ch]+=wet*bus[:-k,1-ch]
bus[:N//3]*=np.linspace(0,1,N//3)[:,None]
bus[-2*N:]*=np.linspace(1,0,2*N)[:,None]**1.5
bus=np.tanh(bus*1.6)
bus*=.79/np.abs(bus).max()
print('rms dB',20*np.log10(np.sqrt(np.mean(bus*bus))))
with wave.open(str(Path(sys.argv[1])),'wb') as f:
    f.setparams((2,2,N,0,'NONE','NONE'))
    f.writeframes((32767*bus).astype('<i2').tobytes())
