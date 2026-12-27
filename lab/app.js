import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {gunzipSync,strFromU8} from 'fflate';

const $=id=>document.getElementById(id);
const unpack=s=>gunzipSync(Uint8Array.from(atob(s),x=>x.charCodeAt(0)));
const decode=s=>JSON.parse(strFromU8(unpack(s)));
const {scenes,chunks,stats}=window.offline, data=decode(stats);
const tasks=['peg','tool','poke'], labels=['Штифт','Крюк','Толчок'];
const methods=['uniform','guided','paired','calibrated'];
const display=m=>m[0].toUpperCase()+m.slice(1);
const pct=x=>(100*x).toFixed(2).replace('.',',').replace('-','−');
const sign=x=>(x>0?'+':'')+pct(x);
const mark=(id,on)=>$(id).setAttribute('aria-pressed',String(on));
const stage=$('stage'), clock=$('tick');
const vec=([x,y,z])=>new T.Vector3(x,z,-y);
let task,view='whole',screen='motion',rows,tick=0,end=0,stamp=0,playing=false,paths=false;
let renderer,world,cam,controls,asset,tracks,lines,dirty=true,ticket=0,resize;
const succeed=y=>y?'Успех':'Промах';
const label=i=>['Uniform','Calibrated'][i];
function pause(){playing=false;$('run').textContent='Старт'}
function frame(n){
    tick=Math.max(0,Math.min(end,Math.round(n)));clock.value=tick;
    $('time').textContent='Такт '+tick+' / '+end+'  '+(tick/20).toFixed(2).replace('.',',')+' с';
    rows.forEach(({row,events},j)=>{
      const now=events.find(e=>e.tick>=tick);
      $('result'+j).textContent=tick>=row.steps?succeed(row.success):(now?'Действие '+now.op:'Удержание');
    });
    const at=rows[1].events.findIndex(e=>e.tick>=tick);
    Array.from($('actions').children).forEach((el,k)=>el.setAttribute('aria-pressed',String(k===at)));
    dirty=true;
}
function jump(n){pause();frame(n)}
function play(){
    if(playing)return pause();
    if(tick===end)frame(0);
    stamp=performance.now()-tick*50/(+$('speed').value);
    playing=true;$('run').textContent='Пауза';
}
function camera(name){
    view=name;
    for(const k of ['whole','close','top'])mark(k,k===name);
    if(!cam)return;
    const r=rows[1],s=r.series[0];
    let target=new T.Vector3(-.15,.2,0),offset=new T.Vector3(.92,.66,1.58);
    if(name==='top'){target.set(-.08,.035,0);offset.set(.001,1.43,.001)}
    if(name==='close'){
       if(task==='peg'){
          const [x,y,z,w,a,b,c]=s.box;
          const local=new T.Vector3(-r.spec.half[0],r.spec.hole[1],r.spec.hole[2]);
          local.applyQuaternion(new T.Quaternion(a,b,c,w)).add(new T.Vector3(x,y,z));
          target=vec([local.x,local.y-.054,local.z+.01]);offset.set(.39,.15,.32);
       }else{
          target=vec(s.cube);
          target.x=task==='tool'?.02:target.x+.025;
          target.y=.042;
          offset.set(task==='tool'?.28:.34,.58,task==='tool'?.82:.48);
       }
    }
    cam.position.copy(target.clone().add(offset));controls.target.copy(target);controls.update();dirty=true;
}
function init(){
    if(renderer)return;
    renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});
    renderer.setPixelRatio(Math.min(1.7,devicePixelRatio));
    renderer.toneMapping=T.ACESFilmicToneMapping; renderer.toneMappingExposure=1.18;
    renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
    stage.appendChild(renderer.domElement);
    world=new T.Scene();cam=new T.PerspectiveCamera(36,1,.005,35);
    controls=new OrbitControls(cam,renderer.domElement);
    controls.minDistance=.12;controls.maxDistance=3.7;controls.maxPolarAngle=Math.PI/2-.022;
    controls.addEventListener('change',()=>dirty=true);
    world.add(new T.HemisphereLight(0xe4f3ff,0x8999b4,1.45));
    for(const [x,y,z,c,p] of [[.5,2,1.1,0xffeee0,2.4],[-1.3,1,-1.25,0x85d7ff,2.6],[1.6,.6,-.6,0xb7eaff,1.3]]){
        let l=new T.DirectionalLight(c,p);l.position.set(x,y,z);
        if(p===2.4){
            l.castShadow=true;Object.assign(l.shadow.camera,{top:1,bottom:-1,left:-1,right:1,near:.1,far:5});
            l.shadow.mapSize.set(1024,1024);l.shadow.bias=-.00015;l.shadow.normalBias=.001;
        }
        world.add(l);
    }
    resize=()=>{
        if(!stage.clientWidth||!stage.clientHeight)return;
        let w=stage.clientWidth,h=stage.clientHeight;
        renderer.setSize(w,h,false);cam.aspect=w/2/h;cam.updateProjectionMatrix();dirty=true;
    };
    new ResizeObserver(resize).observe(stage);resize();
}
function draw(){
    const w=stage.clientWidth,h=stage.clientHeight;
    renderer.setScissorTest(true);
    for(let i=0;i<2;++i){
        const x=i*Math.floor(w/2),wide=i?w-x:Math.floor(w/2);
        renderer.setViewport(x,0,wide,h);renderer.setScissor(x,0,wide,h);
        let sample=rows[i].series[Math.min(rows[i].row.steps,tick)];
        tracks.forEach(obj=>{
            const [px,py,pz,qw,qx,qy,qz]=sample[obj.userData.trace_key];
            obj.position.set(px,pz,-py);obj.quaternion.set(qx,qz,-qy,qw).normalize();
        });
        lines.forEach((v,j)=>v.visible=paths&&j===i);
        renderer.render(world,cam);
    }
    renderer.setScissorTest(false);dirty=false;
}
function dispose(obj){
    world.remove(obj);
    obj.traverse(o=>{o.geometry?.dispose();if(o.material)for(const m of [].concat(o.material))m.dispose()});
}
function eventTick(r,what){
    const c=r.events.find(e=>e.op==='C')?.tick||0;
    return what==='C'?c:r.events.find(e=>e.op===what&&e.tick>c)?.tick||c;
}
function pathFor(r,i){
    const first=eventTick(r,'C'),last=eventTick(r,'P');
    const name=Object.keys(r.series[0]).find(s=>s.endsWith('_hand_tcp'));
    const points=r.series.slice(first,last+1).map(z=>vec(z[name]));
    const geo=new T.BufferGeometry().setFromPoints(points);
    const mat={color:i===0?'#ffa879':'#73edd4',depthTest:false,depthWrite:false,toneMapped:false,transparent:true};
    const group=new T.Group();
    group.add(new T.Line(geo,new T.LineBasicMaterial(mat)),new T.Points(geo,new T.PointsMaterial({...mat,size:4,sizeAttenuation:false})));
    world.add(group);return group;
}
async function loadView(){
    const id=++ticket;
    $('message').hidden=false;$('message').textContent='Подготовка модели…';
    try{
       init();
       if(asset){dispose(asset);lines.forEach(dispose);asset=null}
       const {head,refs}=scenes[task],prefix=unpack(head);
       const bytes=new Uint8Array(new DataView(prefix.buffer,prefix.byteOffset).getUint32(8,true));
       bytes.set(prefix);for(const [at,key] of refs)bytes.set(unpack(chunks[key]),at);
       const gltf=await new GLTFLoader().parseAsync(bytes.buffer,'');
       if(id!==ticket){dispose(gltf.scene);return}
       tracks=[];
       gltf.scene.traverse(o=>{
          if(o.userData.trace_key)tracks.push(o);
          if(o.isMesh){
              const k=o.userData.element_id||o.parent?.userData.element_id;
              if(!k||!o.material)throw Error('Missing element '+o.name);
              if(k==='Floor')o.visible=false;
              o.castShadow=!!(o.userData.trace_key||o.parent?.userData.trace_key);
              o.receiveShadow=true;
          }
       });
       if(tracks.length!==13||!tracks.every(o=>rows.every(r=>o.userData.trace_key in r.series[0])))throw Error('Unmatched motion keys');
       asset=gltf.scene;world.add(asset);lines=rows.map(pathFor);resize();camera('whole');$('message').hidden=true;
    }catch(e){
       if(id===ticket)$('message').textContent='Для 3D требуется WebGL 2. Таблица испытаний доступна без него. Видеоверсия находится в папке film.';
       console.error(e);
    }
}
const table=(cols,body)=>'<table><thead><tr>'+cols.map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+
    body.map(row=>'<tr>'+row.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function updateMatrix(){
   const i=+$('trial').value,cur=data.trials[task][i];
   $('trials').replaceChildren();
   for(const m of methods){
       const row=cur[m],name=document.createElement('span'),bits=document.createElement('div');
       name.textContent=display(m)+'   '+[...row.y].filter(z=>z==='1').length+'/128';
       bits.className='bits';
       [...row.y].forEach((z,k)=>{
           const b=document.createElement('i');if(z==='1')b.className='ok';
           b.title=display(m)+' · '+(base()+k)+' · '+succeed(z==='1');
           b.onclick=()=>{$('scene').value=k;updateScene()};bits.appendChild(b);
       });
       $('trials').append(name,bits);
   }
   updateScene();
}
function base(){return (4+tasks.indexOf(task))*1000000+100000}
function updateScene(){
   const i=+$('trial').value,k=+$('scene').value;
   $('sceneLabel').textContent='№ '+(k+1)+' из 128';$('seed').textContent='Сцена '+(base()+k);
   document.querySelectorAll('.bits').forEach(bits=>[...bits.children].forEach((e,j)=>e.classList.toggle('here',j===k)));
   $('detail').innerHTML=table(['Метод','Код','Поколение','Вбок','Вверх','Захват','Такты','Итог'],
    methods.map(m=>{const r=data.trials[task][i][m],p=r.program;
      return [display(m),'<code>'+p.ops+'</code>',r.g,p.y,p.z,p.grasp,r.ticks[k],succeed(r.y[k]==='1')]}));
}
const historyBook=decode(window.offline.history);
function labelsFor(key,index){
  const meanings={A:index?'Поднять':'Подойти',S:'Опустить',C:'Сжать',H:'Перенести',P:'Подвести',W:'Выждать',F:{tool:'Потянуть',peg:'Вставить',poke:'Толкнуть'}[task],O:'Разжать',R:'Отвести'};
  return meanings[key]||key;
}
function actions(){
  const target=$('actions');target.replaceChildren();
  rows[1].events.forEach((op,k)=>{
    const b=document.createElement('button');b.innerHTML='<b>'+op.op+'</b>'+labelsFor(op.op,k);
    b.title='Перейти к концу действия, такт '+op.tick;b.onclick=()=>jump(op.tick);target.append(b);
  });
}
function editName(a){
  const [parent,type,field,d]=a;
  const desc={qwen:'Qwen',elite:'Сохранён лидер',center:'Центр',probe:({grasp:'Захват',y:'Боковой сдвиг',z:'Высота'}[field]||'')+' '+(d>0?'+':'')+d,dwell:'Вторая пауза',timing:'Скорость',lift:'Подъём',faster:'Ускорение'};
  return desc[type]||type;
}
function refreshSearch(g=0){
  const i=Number($('searchTrial').value),line=historyBook[task][i],s=line.history,gen=s[g];
  $('generations').replaceChildren();
  s.forEach((r,j)=>{
    const b=document.createElement('button');
    b.style.height=(46+r.score*2.85)+'px';
    b.setAttribute('aria-pressed',String(j===g));b.title='Поколение '+(j+1)+', успехов '+r.score+' из 32';
    b.innerHTML='<b>'+r.score+'</b><small>'+(j+1)+(line.selected===j?' ★':'')+'</small>';
    b.onclick=()=>refreshSearch(j);$('generations').append(b);
  });
  $('pathSummary').textContent='Успехи лидера на 32 проверочных сценах. Выберите поколение от 1 до 8. Звезда отмечает выбор для теста.';
  $('genName').textContent='Поколение '+(g+1)+' · '+96*(g+1)+' оценок';
  $('validation').textContent='Проверка лидера   '+gen.score+' из 32';
  $('pop').innerHTML=table(['Происхождение','Программа','По горизонтали','По высоте','Захват','Успехи'],gen.pop.map(p=>[editName(p.origin),p.ops,p.y,p.z,p.grasp,p.train+' / 8']));
  $('pop').querySelectorAll('tbody tr')[gen.winner].classList.add('active');
  const best=s[line.selected],winner=best.pop[best.winner];
  $('winner').innerHTML='<span>Итог поиска &nbsp;<code>'+winner.ops+'</code> &nbsp;·&nbsp; поколение '+(line.selected+1)+' &nbsp;·&nbsp; тест '+line.passed+' из 128</span><button id="watch"></button>';
  const example=scenes[task].trial===i;
  $('watch').textContent=example?'Исполнить выбранную программу в 3D':'Открыть все 128 исходов';
  $('watch').onclick=()=>{if(example){mode('motion');jump(0);play()}else{$('trial').value=i;mode('analysis');updateMatrix()}};
}
for(let i=0;i<24;i++)$('searchTrial').add(new Option(String(i+1),i));
$('searchTrial').onchange=()=>refreshSearch();
$('modeEvolution').onclick=()=>mode('evolution');

function choose(next){
    pause();task=next;
    for(const t of tasks)mark(t,t===task);
    const entry=scenes[task];rows=decode(entry.trace);
    end=Math.max(...rows.map(r=>r.row.steps));clock.max=end;
    rows.forEach((r,j)=>{
       $('op'+j).textContent=r.program.ops;
       $('off'+j).textContent='Сдвиг захвата '+(r.program.grasp>0?'+':'')+r.program.grasp+' мм';
    });
    $('trial').value=entry.trial;
    $('scene').value=rows[0].row.seed-base();
    $('explain').textContent=['Штифт должен войти в отверстие. Сравните высоту наконечника при подводе.',
      'Крюк должен подтянуть кубик без прямого контакта руки с кубиком.',
      'Стержень толкает кубик к мишени. После толчка рука должна остановиться.'][tasks.indexOf(task)];
    actions();$('searchTrial').value=entry.trial;refreshSearch();frame(0);loadView();updateMatrix();heading();
}
function heading(){
    $('identifier').textContent=screen==='motion'?'Запуск '+(scenes[task].trial+1)+' из 24, сцена '+rows[0].row.seed
        :screen==='evolution'?'Calibrated · проверочная выборка':'24 запуска на задачу, по 768 оценок на поиск';
}
function mode(which){
   pause();screen=which;
   for(const k of ['motion','analysis','evolution'])$(k).hidden=k!==screen;
   mark('modeEvolution',screen==='evolution');mark('mode3',screen==='motion');mark('modeData',screen==='analysis');heading();
   if(screen==='motion'&&resize)resize();
}
$('matrix').innerHTML=table(['Метод',...labels,'Среднее'],methods.map(m=>[display(m),
   ...[...tasks,'macro'].map(k=>pct(data.summary[k].rates[m].mean)+' %')]));
const gain=data.summary.macro.differences.uniform.adjusted;
$('contrast').textContent='Calibrated относительно Uniform по трём задачам '+sign(gain.mean)+' п. п. Скорректированный интервал от '+sign(gain.lo)+' до '+sign(gain.hi)+' п. п. У каждой задачи одинаковый вес.';
for(let i=0;i<24;i++)$('trial').add(new Option(String(i+1),i));
$('scene').oninput=updateScene;$('trial').onchange=updateMatrix;
$('mode3').onclick=()=>mode('motion');$('modeData').onclick=()=>mode('analysis');
for(const t of tasks)$(t).onclick=()=>choose(t);
for(const n of ['whole','top','close'])$(n).onclick=()=>camera(n);
$('run').onclick=play;clock.oninput=()=>jump(+clock.value);
$('speed').onchange=()=>{if(playing){pause();play()}};
$('start').onclick=()=>jump(0);$('end').onclick=()=>jump(end);
$('grasp').onclick=()=>jump(eventTick(rows[1],'C'));$('gate').onclick=()=>jump(eventTick(rows[1],'P'));
$('path').onclick=()=>{paths=!paths;mark('path',paths);dirty=true};
window.addEventListener('keydown',e=>{
    if(screen!=='motion'||e.altKey||e.ctrlKey||e.metaKey||['INPUT','SELECT'].includes(e.target.tagName))return;
    if(e.code==='Space'){e.preventDefault();play()}
    else if(e.code==='ArrowRight'||e.code==='ArrowLeft'){e.preventDefault();jump(tick+(e.code==='ArrowRight'?1:-1))}
});
function loop(t){
    if(playing){
        const n=Math.floor((t-stamp)*Number($('speed').value)/50);
        if(n!==tick)frame(n);if(n>=end)pause();
    }
    if(screen==='motion'&&asset&&dirty)draw();
    requestAnimationFrame(loop);
}
choose(location.hash==='#hook'?'tool':'peg');if(location.hash==='#hook')mode('evolution');requestAnimationFrame(loop);
