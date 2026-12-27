"""Edit native Blender camera streams and research telemetry into a 120 s film.
Run from the root. Numbers are taken from the run history and the audited tables.
"""
from pathlib import Path
from measure import terminal
pair=[terminal(m) for m in ('uniform','calibrated')]
assert pair[0]['seed']==pair[1]['seed']==4100001
import cv2 as cv,numpy as np,subprocess as sp,sys,os,json,math,functools
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
cv.setNumThreads(1)
BASE=Path(__file__).resolve().parents[1]
work=Path(sys.argv[1])
W,H,FPS=1920,1080,20
fontpath=Path(os.environ.get('FILM_FONTS','C:/Windows/Fonts'))
log=json.loads((BASE/'lab/history.json').read_bytes())['tool'][0]
gens=log['history']
allresults=json.loads((BASE/'experiment/tables/results.json').read_bytes())['results']
summary=allresults['macro']
events=json.loads((BASE/'film/raw/tool-win-calibrated.json').read_bytes())['events']
def col(hex):return tuple(bytes.fromhex(hex)[::-1])
white=col('F5FAFC');ice=col('6AF0DE');grey=col('B5CBDA');amber=col('FFBF76');muted=col('476374');dark=col('071725');line=col('233D50');blue=col('74C0FF')
@lru_cache(40)
def font(size,k):return ImageFont.truetype(str(fontpath/(['segoeui','segoeuib','consola','segoeuil'][k]+'.ttf')),size)
@lru_cache(440)
def glyph(s,size,k):
    ft=font(size,k)
    x,y,r,b=ft.getbbox(s)
    img=Image.new('L',(r-x+6,b-y+6))
    ImageDraw.Draw(img).text((3-x,3-y),s,255,font=ft)
    return np.array(img),int(ft.getlength(s))
def text(f,x,y,s,size=40,c=white,k=0,alpha=1,align='l'):
    if alpha<=0 or not s:return
    g,w=glyph(str(s),size,k)
    x,y=round(x)-3,round(y)-3
    if align=='r':x-=w
    if align=='c':x-=w//2
    h,w=g.shape
    if not(0<=x<=W-w and 0<=y<=H-h):raise ValueError((s,x,y,w,h))
    t=f[y:y+h,x:x+w]
    if alpha<1:g=cv.convertScaleAbs(g,alpha=alpha)
    m=cv.cvtColor(g,cv.COLOR_GRAY2BGR)
    cv.add(cv.multiply(t,cv.bitwise_not(m),scale=1/255),cv.multiply(m,(*c,0),scale=1/255),dst=t)
def sat(u):return max(0,min(1,u))
def smooth(u):u=sat(u);return u*u*(3-2*u)
def seg(f,x,y,x2,y2,c=line,w=2):cv.line(f,(round(x),round(y)),(round(x2),round(y2)),c,w,cv.LINE_AA)
def disc(f,x,y,r,c):cv.circle(f,(int(x),int(y)),int(r),c,-1,cv.LINE_AA)
def gradient(f,top=False,side=False):
    key=(top,side)
    if key not in masks:
        if side: a=np.clip(np.linspace(2.38,-1.56,W),0,1)[None,:]
        else:
            a=np.clip(np.linspace(-2.0,1.20,H),0,1)[:,None]
            if top:a=a[::-1]
        masks[key]=cv.cvtColor(np.broadcast_to((235*a).astype('uint8'),(H,W)).copy(),cv.COLOR_GRAY2BGR)
    m=masks[key]
    cv.add(cv.multiply(f,cv.bitwise_not(m),scale=1/255),cv.multiply(m,(*dark,0),scale=1/255),dst=f)
def fade(f,a):return cv.convertScaleAbs(f,alpha=max(0,min(1,a))) if a<1 else f
def title(f,line1,line2='',sub='',u=1,x=105,y=810):
    gradient(f)
    a=smooth(u*2.7);y+=int((1-a)*22)
    if line1:text(f,x,y,line1,32,ice,1,a)
    if line2:text(f,x,y+65,line2,64,white,1,a)
    if sub:text(f,x,y+154,sub,35,grey,0,a)
def panel():
    a=np.full((H,W,3),dark,np.uint8)
    return a
def stage(f,s1,s2,dt):
    seg(f,102,100,172,100,ice,5)
    text(f,202,86,s1,30,ice,1)
    text(f,100,166+18*(1-smooth(dt*2)),s2,68,white,1,smooth(dt*2))
def pct(v):return f'{100*v:.2f}'.replace('.',',')
def getpath(code):
    t,cam=code.split(':')
    return work/'streams'/({'p':'peg','h':'tool','r':'poke','u':'peg','v':'tool'}[t]+'-win-'+('uniform' if t in 'uv' else 'calibrated')+'-'+cam+'.mp4')
masks={}
captures={}
def view(code,i,w=W,h=H):
    i=max(0,round(i))
    if code not in captures:
        name=getpath(code)
        if not name.exists():raise FileNotFoundError(name)
        src=cv.VideoCapture(str(name),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
        assert src.isOpened() and abs(src.get(cv.CAP_PROP_FPS)-20)<.01,code
        captures[code]=[src,-1,None]
    item=captures[code];src=item[0]
    if i<item[1] or i-item[1]>22:
        src.set(cv.CAP_PROP_POS_FRAMES,i);item[1]=i-1
    while item[1]<i:
        ok,img=src.read()
        if not ok:raise ValueError((code,i))
        item[1]+=1;item[2]=img
    im=item[2]
    return im.copy() if im.shape[:2]==(h,w) else cv.resize(im,(w,h),interpolation=cv.INTER_LINEAR)
def shot(t,a,b,name,first,last):
    return view(name,first+(last-first)*sat((t-a)/(b-a-.05)))
def frame(t):
    if t<10:
        if t<3.25:
            f=shot(t,0,3.25,'p:Hero',0,40)
            return fade(f,smooth(t/.65))
        if t<5.55:return shot(t,3.25,5.55,'p:Macro',7,41)
        if t<7.85:return shot(t,5.55,7.85,'h:Follow',2,36)
        return shot(t,7.85,10,'r:Detail',10,32)
    if t<17:
        f=shot(t,10,17,'h:Hero',0,63)
        gradient(f,side=True);a=smooth((t-10)*1.6)
        text(f,100,192,'FRANKA PANDA     /     MANISKILL',31,ice,1,a)
        for i,s in enumerate(['Эволюционный','поиск программ','движения робота']):
            k=smooth((t-10.12-.13*i)*1.9)
            text(f,99,308+i*119+int(22*(1-k)),s,91,white,1,k)
        text(f,103,752,'Какие правки улучшают захват?',44,ice,0,smooth((t-11.5)*1.3))
        return f
    if t<21:
        f=shot(t,17,21,'p:Bench',0,49)
        title(f,'НАБЛЮДЕНИЯ','Две камеры RGB-D и датчики суставов',u=t-17,y=847)
        return f
    if t<25:
        f=shot(t,21,25,'u:Macro',1,42)
        title(f,'ШТИФТ     /     UNIFORM','Захват есть, но штифт не вошёл',u=t-21,y=847)
        return f
    if t<35:
        dt=t-25
        f=panel()
        stage(f,'01     /     ГЕНЕРАЦИЯ','Qwen предлагает восемь программ',dt)
        text(f,104,294,'Задача для робота',32,grey)
        text(f,104,359,'Подтянуть кубик крюком',50,white,1)
        f[465:915,102:902]=view('h:Tool',min(36,dt*4),800,450)
        text(f,102,955,'Фрагмент итоговой траектории',29,grey)
        text(f,1030,299,'Программа',32,grey)
        text(f,1800,299,'Успехи',32,grey,0,1,'r')
        for j,p in enumerate(gens[0]['pop']):
            y=381+j*74
            a=smooth((dt-.5-.21*j)*2.7);b=smooth((dt-3.1-.29*j)*2.6)
            win=j==gens[0]['winner'] and dt>=6.5
            text(f,1032,y,p['ops'],46,ice if win else white,2,a)
            for k in range(8):
                if b>.45:disc(f,1470+25*k,y+17,7,ice if k<p['train'] else muted)
            text(f,1802,y,str(p['train'])+' / 8',40,ice if win else grey,1 if win else 0,b,'r')
            if win:seg(f,1004,y-6,1004,y+43,ice,6)
        return f
    if t<45:
        dt=t-35
        n=round(100*sat(dt/9.95))
        f=view('h:Hero' if n<63 else 'h:Tool',n)
        gradient(f)
        now=next((k for k,e in enumerate(events) if e['tick']>=n),7)
        desc=['Подойти к крюку','Опустить захват','Сжать пальцы','Поднять крюк','Перенести за кубик','Подвести к кубику','Потянуть на себя','Удержать']
        text(f,99,803,'КРЮК     /     ПОСЛЕ ПОИСКА',29,ice,1)
        for j,e in enumerate(events):
            xx=103+j*104
            text(f,xx,872,e['op'],75,ice if j==now else white,2)
            if j==now:seg(f,xx,969,xx+40,969,ice,6)
        text(f,1810,889,desc[now],56,white,1,1,'r')
        seg(f,103,1010,1810,1010,muted,3);seg(f,103,1010,103+17.07*n,1010,ice,4)
        return f
    if t<55:
        dt=t-45
        f=panel()
        stage(f,'02     /     МУТАЦИИ','Где захватить крюк и как его подвести?',dt)
        text(f,106,291,'Лидер, заданный центр и шесть смещений',39,grey)
        f[409:895,104:968]=view('h:Follow',dt*3.68,864,486)
        text(f,1042,391,'Параметр, мм',31,grey)
        for j,s in enumerate(['− шаг','Центр','+ шаг']):
            text(f,1460+143*j,391,s,31,ice if j==1 else grey,1,1,'c')
        for j,(s,key) in enumerate([('Вбок','y'),('По высоте','z'),('Вдоль крюка','grasp')]):
            y=508+j*132
            seg(f,1044,y-37,1814,y-37,line)
            text(f,1042,y,s,40,white,0)
            pop=gens[1]['pop']
            center=next(p[key] for p in pop if p['origin'][1]=='center')
            vals=sorted([p[key] for p in pop if p['origin'][1:3]==['probe',key]]+[center])
            assert len(vals)==3
            for k,val in enumerate(vals):
                a=smooth((dt-.55-j*1.35-(.5 if k!=1 else 0))*2)
                text(f,1460+k*143,y,str(val).replace('-','−'),49,ice if k==1 else white,1,a,'c')
        text(f,104,950,'Сравниваем восемь программ на одних и тех же восьми сценах.',36,ice,0,smooth(dt-5))
        return f
    if t<65:
        dt=t-55
        f=panel()
        stage(f,'03     /     ОТБОР','Лидер улучшил результат с 23 до 30 из 32',dt)
        text(f,104,277,'Крюк   /   один запуск поиска   /   проверка лидеров',37,grey)
        for val in (20,24,28,32):
            y=896-39*(val-20)
            seg(f,200,y,1786,y,line)
            text(f,162,y-16,str(val),32,grey,2,1,'r')
        for k,r in enumerate(gens):
            a=smooth((dt-.5-k*.63)*2)
            if a==0:break
            x=227+k*215;y=896-39*(r['score']-20)
            if k:
                prev=896-39*(gens[k-1]['score']-20)
                seg(f,x-215,prev,x-215+215*a,prev+(y-prev)*a,ice,6)
            if a>.91:
                disc(f,x,y,13,ice if k!=log['selected'] else amber)
                text(f,x,y-70,str(r['score']),43,amber if k==log['selected'] else white,1,1,'c')
            text(f,x,923,str(k+1),35,grey,2,1,'c')
        text(f,1000,998,'Поколение',32,grey,0,1,'c')
        if dt>5.85:
            a=smooth(dt-5.85)
            text(f,940,705,'Выбран лидер 4-го поколения',44,amber,1,a)
            text(f,940,770,'Тест на новых сценах    '+str(log['passed'])+' из 128',36,white,0,a)
        return f
    if t<77:
        if t<67.7:
            f=shot(t,65,67.7,'p:Hero',0,18)
            title(f,'01     /     ШТИФТ','Вставить штифт в гнездо',u=t-65,y=844)
        elif t<70.25:f=shot(t,67.7,70.25,'p:Grip',2,24)
        else:
            f=panel()
            text(f,89,74,'ШТИФТ     /     СЦЕНА 4 100 001',30,ice,1)
            text(f,89,142,'Последние 42 такта каждой попытки',55,white,1)
            n=42*sat((t-70.25)/4.15)
            for j,(name,rec) in enumerate(zip(('u:Macro','p:Macro'),pair)):
                x=64+912*j
                f[268:763,x:x+880]=view(name,n,880,495)
                color=ice if rec['success'] else amber
                text(f,x+9,802,rec['method'].capitalize(),47,color,1)
                text(f,x+853,808,str(rec['ticks'])+' такт'+('а' if rec['ticks']==82 else 'ов'),39,grey,0,1,'r')
                a=smooth((t-74.36)*2.6)
                val=('{:.1f}'.format(rec['local_mm'][0])).replace('.',',').replace('-','−')
                text(f,x+9,891,('Успех' if rec['success'] else 'Промах')+'     x = '+val+' мм',43,color,1,a)
            text(f,74,986,'x — положение кончика вдоль оси гнезда. Ноль соответствует центру.',31,grey)
        return f
    if t<89:
        if t<81.2:
            f=shot(t,77,81.2,'h:Hero',0,45)
            title(f,'02     /     КРЮК','Дотянуться до кубика инструментом',u=t-77,y=844)
        elif t<84.75:f=shot(t,81.2,84.75,'h:Tool',45,75)
        else:f=shot(t,84.75,89,'h:Follow',12,37)
        return f
    if t<100:
        if t<92.95:
            f=shot(t,89,92.95,'r:Hero',0,19)
            title(f,'03     /     СТЕРЖЕНЬ','Толчком переместить кубик в цель',u=t-89,y=844)
        elif t<98:f=shot(t,92.95,98,'r:Detail',9,28)
        else:f=shot(t,98,100,'r:Hero',38,50)
        return f
    if t<109.25:
        f=panel();dt=t-100
        stage(f,'04     /     ТЕСТ НА НОВЫХ СЦЕНАХ','Как менялась доля успешных попыток',dt)
        text(f,106,284,'Три задачи     /     24 запуска на задачу     /     128 общих сцен на задачу',38,grey)
        for k,m in enumerate(['uniform','fixed','calibrated']):
            val=summary['rates'][m]['mean'];u=smooth((dt-.24-.62*k)/1.14)
            color=[grey,blue,ice][k];y=415+142*k
            text(f,105,y,m.capitalize(),46,color,1)
            text(f,105,y+59,['Обычная мутация','Готовая настройка','Поиск вокруг настройки'][k],29,grey)
            seg(f,520,y+31,1540,y+31,line,32)
            if u>0:seg(f,520,y+31,520+1020*u*val,y+31,color,32)
            text(f,1800,y+7,pct(val)+' %',52,color,1,u,'r')
        a=smooth((dt-3.0)/.75)
        gain=summary['differences']['uniform']['adjusted']
        seg(f,105,849,1810,849,line,2)
        text(f,105,900,'+'+pct(gain['mean'])+' п. п.',71,ice,1,a)
        text(f,685,889,'Calibrated по сравнению с Uniform',42,white,1,a)
        text(f,685,950,'Скорректированный интервал от +'+pct(gain['lo'])+' до +'+pct(gain['hi'])+' п. п.',34,grey,0,smooth(dt-3.45))
        return f
    if t<115:
        f=panel();dt=t-109.25
        stage(f,'04     /     ТРИ ЗАДАЧИ','Сколько добавил поиск после калибровки?',dt)
        text(f,106,292,'По 9 216 испытаний каждого метода на одних и тех же сценах',39,grey)
        counts=[round(9216*summary['rates'][m]['mean']) for m in ('uniform','fixed','calibrated')]
        assert counts==[6976,7968,8155]
        for j,(desc,n,c) in enumerate(zip(('Настройка относительно Uniform','Поиск относительно Fixed'),np.diff(counts),(blue,ice))):
            a=smooth((dt-.3-j*.55)*2.1);y=433+j*206
            text(f,107,y,'+'+str(n),105,c,1,a)
            text(f,532,y+5,desc,49,white,1,a)
            text(f,533,y+83,'+'+pct(n/9216)+' п. п.',45,c,1,a)
        d=summary['differences']['fixed']
        seg(f,105,847,1810,847,line,2)
        text(f,107,913,'95%-й интервал разницы с Fixed от +'+pct(d['lo'])+' до +'+pct(d['hi'])+' п. п.',42,grey,0,smooth(dt-1.6))
        return f
    f=shot(t,115,120,'p:Hero',40,82);gradient(f,side=True)
    a=smooth((t-115)*2)
    text(f,98,215,'ТРИ ЗАДАЧИ     /     MANISKILL',31,ice,1,a)
    text(f,96,327,'1 179',133,white,1,a)
    text(f,96,486,'дополнительных',68,white,1,a)
    text(f,96,578,'успехов в симуляторе',65,white,1,a)
    text(f,100,719,'Calibrated в сравнении с Uniform',39,ice,0,smooth((t-115.6)*2))
    return fade(f,smooth((120-t)/.8))
if __name__=='__main__':
    times=[1,4.5,7.4,9.45,14,20,24,33,38,44,52,63,66.8,69.9,72,75.6,79.7,83,87,91,96,99,105,108,112,114,118]
    if '--check' in sys.argv:
        rows=[]
        for t in times:
            if '--early' in sys.argv and 17<=t<21: t=16
            try:f=frame(t)
            except Exception:
                print('At',t,flush=True)
                raise
            rows.append(cv.resize(f,(448,252),interpolation=cv.INTER_AREA))
        cv.imwrite(str(work/'check'/'movie.jpg'),np.vstack([np.hstack(rows[i:i+3]) for i in range(0,len(rows),3)]),[1,95])
        sys.exit()
    out=BASE/'film'/'Panda.mp4'
    proc=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','20','-i','-','-i',str(work/'music.wav'),
           '-map','0:v','-map','1:a','-c:v','libx264','-preset','veryfast','-threads','3','-crf','17','-pix_fmt','yuv420p','-g','40','-c:a','aac','-b:a','192k','-movflags','+faststart',
           '-metadata','title=Evolutionary Discovery of Robot Motion Planners','-metadata','comment=ManiSkill simulation, motion replay in Blender',str(work/'film.mp4')],stdin=sp.PIPE)
    try:
        for i in range(2400):
            if i%100==0:print('At',i/20,flush=True)
            f=frame(i/20)
            proc.stdin.write(memoryview(f))
    finally:proc.stdin.close()
    assert proc.wait()==0
    (work/'film.mp4').replace(out)
    print(out,out.stat().st_size)
