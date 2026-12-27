"""Cut the four Blender renders into a silent 21 s synchronized demonstration. Python, Pillow and FFmpeg."""
from pathlib import Path
import json,sys,subprocess,functools
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).resolve().parent
folder=Path(sys.argv[1]);destination=Path(sys.argv[2])
fonts=Path(sys.argv[3])
def get(f):return json.loads((D/f).read_bytes())
success=get('replay/success.json');control=get('replay/zero.json')
assert success['series'][:118]==control['series'][:118]
assert success['row']['steps']==control['row']['steps']==158
assert success['row']['seed']==control['row']['seed']==43000000
effect=get('tables/results.json')['timing']['on_zero']
shift=abs(next(r for op,r,_ in success['row']['notes'] if op=='servo'))
navy='#0B202D';white='#F4F9FB';teal='#65E4CE';orange='#FFBA7B';grey='#BCD1D9'
@functools.lru_cache(maxsize=48)
def font(size,bold):
    return ImageFont.truetype(str(fonts/('seguisb.ttf' if bold else 'segoeui.ttf')),size)
def text(frame,x,y,label,size=40,tint=white,bold=False):
    style=font(size,bold)
    box=ImageDraw.Draw(frame).textbbox((x,y),label,font=style,anchor='lt')
    assert 0<=box[0] and box[2]<1920 and box[3]<1080,(label,box)
    ImageDraw.Draw(frame).text((x,y),label,tint,font=style,anchor='lt')
def fmt(n,d=3):return f'{n:.{d}f}'.replace('.',',')
def decode(name,n,hw):
    p=folder/(name+'.mp4')
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-of','json',
                  '-show_entries','stream=nb_frames,width,height,avg_frame_rate',str(p)]))['streams'][0]
    assert int(data['nb_frames'])==n and data['avg_frame_rate']=='20/1'
    assert 16*data['height']==9*data['width']
    cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(p),'-filter_threads','1',
         '-vf','scale=%d:%d:flags=lanczos'%hw,'-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    try:
        for _ in range(n):
            b=proc.stdout.read(3*hw[0]*hw[1])
            yield Image.frombytes('RGB',hw,b)
        assert not proc.stdout.read(1)
    finally:
        proc.stdout.close()
        assert not proc.wait()
def shade(im,top,peak=222):
    h=300
    grad=Image.new('L',(1,h));grad.putdata([round(peak*(1-i/(h-1))**1.55) for i in range(h)])
    grad=grad.resize((1920,h))
    if not top:grad=grad.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    im.paste(navy,(0,0 if top else 1080-h,1920,h if top else 1080),grad)
def begin():
    for i,im in enumerate(decode('success-Wide',36,(1920,1080))):
        shade(im,True)
        text(im,62,49,'Два контакта',67,white,True)
        text(im,65,142,'Зазор 0,5 мм с каждой стороны',35,white)
        text(im,1486,60,'FRANKA  PANDA',34,teal,True)
        text(im,1487,113,'PlugCharger-v1',32)
        yield im,25 if not i else 1
    for i,im in enumerate(decode('success-Bench',81,(1920,1080)),36):
        shade(im,False)
        text(im,66,904,('Захват вилки' if i<=51 else 'Подъём' if i<=68 else 'Перенос' if i<=91 else 'Подход к гнезду'),52,white,True)
        text(im,68,984,'Запись движения в симуляторе   /   20 тактов в секунду',32,grey)
        yield im,1
def compare():
    size=(912,513)
    left=decode('zero-Contacts',42,size);right=decode('success-Contacts',42,size)
    for i,(a,b) in enumerate(zip(left,right,strict=True)):
        im=Image.new('RGB',(1920,1080),navy)
        text(im,54,57,'Одинаковое время, разный сдвиг',61,white,True)
        text(im,1453,72,'Замедлено в 4 раза',36,grey)
        im.paste(a,(38,244));im.paste(b,(970,244))
        text(im,54,169,'Нулевой сдвиг',42,orange,True)
        text(im,987,169,'Поправка по камере  '+fmt(shift)+' мм',42,teal,True)
        def note(ln1,ln2):
            text(im,53,838,ln1,48,white,True)
            text(im,55,934,ln2,34,grey)
        if i<=9:
            note('Камера измеряет положение контактов','В обоих случаях робот тратит девять тактов на уточнение позиции.')
        elif i<35:
            note('Вилка движется к гнезду','Сцена 43000000   /   Захват, маршрут и время движения совпадают')
        else:
            note('Конец движения','Проверяется положение вилки в гнезде. Робот продолжает удерживать корпус.')
        ImageDraw.Draw(im).rectangle((52,1035,52+int(1812*(i+1)/42),1039),fill=teal)
        yield im,23 if i==0 else 4
    still=im.copy()
    ImageDraw.Draw(still).rectangle((0,0,1919,151),fill=navy)
    ImageDraw.Draw(still).rectangle((0,757,1919,1079),fill=navy)
    text(still,51,47,'Ошибка положения в конце движения',58,white,True)
    for x,z,c,word in [(54,control,orange,'Промах'),(987,success,teal,'Успех')]:
        text(still,x,800,word+'     '+fmt(z['row']['distance'])+' мм',52,c,True)
    text(still,54,931,'В 1 536 парных испытаниях',34,grey)
    text(still,536,928,'без сдвига  '+fmt(100*effect['success_b']/effect['n'],2)+'%',37,orange,True)
    text(still,990,928,'с поправкой  '+fmt(100*effect['success_a']/effect['n'],2)+'%',37,teal,True)
    text(still,55,1012,'16 запусков × 96 сцен     /     ManiSkill 3     /     Реконструкция в Blender по позам симулятора',28,grey)
    yield still,92
if __name__=='__main__':
    import itertools
    destination.parent.mkdir(exist_ok=True,parents=True)
    enc=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-s','1920x1080','-pix_fmt','rgb24',
            '-framerate','20','-i','pipe:0','-an','-filter_threads','1','-codec:v','libx264','-threads','2',
            '-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(destination)],stdin=subprocess.PIPE)
    count=0
    try:
        for img,ticks in itertools.chain(begin(),compare()):
            b=img.tobytes()
            for _ in range(ticks):enc.stdin.write(b)
            count+=ticks
    finally:
        enc.stdin.close()
        assert enc.wait()==0
    assert count==420,count
    print(count,'frames at 20 fps')
