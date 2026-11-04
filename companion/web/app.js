'use strict';
const $=id=>document.getElementById(id);
let token='',info={},permissions={},saved=null,tab='remote',previewOn=false,frameBusy=false,frameURL=null,typingBefore='';
let generation=0,connecting=false;
let queue=[],sending=false,pending=null,raf=0,buttons=new Set(),heartbeat=null,apps=[];
let inputSocket=null,inputReady=false,inputId=0;
const inputWaiting=new Map();
// Content-free timing counters for diagnosing intermittent input stalls.
const inputTiming={acks:0,maxAckMs:0,slowAcks:0};
let inputWatchdog=0;
function armInputWatchdog(){
 clearTimeout(inputWatchdog);inputWatchdog=0;
 if(inputWaiting.size)inputWatchdog=setTimeout(()=>{
  // Background tabs suspend timers; let queued socket messages run on return.
  if(document.hidden){armInputWatchdog();return;}
  status('Input connection stopped responding');disconnect();
 },30000);
}
function closeInput(){
 inputReady=false;const old=inputSocket;inputSocket=null;
 if(old)old.close();
 clearTimeout(inputWatchdog);inputWatchdog=0;
 inputWaiting.clear();
}
async function openInput(credential){
 closeInput();
 return new Promise(resolve=>{
  const socket=new WebSocket(`wss://${location.host}/input`);inputSocket=socket;
  const timeout=setTimeout(()=>{if(inputSocket===socket)closeInput();resolve(false);},3000);
  socket.onopen=()=>socket.send(JSON.stringify({token:credential}));
  socket.onmessage=event=>{
   if(inputSocket!==socket)return;
   const message=JSON.parse(event.data);
   if(message.ready){clearTimeout(timeout);inputReady=true;resolve(true);return;}
   const sent=inputWaiting.get(message.id);
   if(typeof sent==='number'){
    const elapsed=performance.now()-sent;
    inputTiming.acks++;inputTiming.maxAckMs=Math.max(inputTiming.maxAckMs,elapsed);
    if(elapsed>250)inputTiming.slowAcks++;
   }
   inputWaiting.delete(message.id);armInputWatchdog();
   if(message.error){status(message.error);if(message.status===403)disconnect();}
   else if(message.result?.message)status(message.result.message);
  };
  socket.onclose=socket.onerror=()=>{
   clearTimeout(timeout);resolve(false);
   if(inputSocket===socket){const wasReady=inputReady;closeInput();if(wasReady&&token)disconnect();}
  };
 });
}
function streamCommand(command){
 if(!inputReady||!inputSocket)return false;
 if(inputWaiting.size>=64||inputSocket.bufferedAmount>65536){disconnect();throw Error('Input connection is too slow. Reconnect.');}
 const id=++inputId;
 const wasEmpty=inputWaiting.size===0;inputWaiting.set(id,performance.now());
 if(wasEmpty)armInputWatchdog();
 inputSocket.send(JSON.stringify({id,command}));return true;
}
const storageKey='computer_remote_trust_v1';
try{saved=JSON.parse(localStorage.getItem(storageKey)||'null');}catch{}
const speedKey='computer_remote_speeds_v1';
let speeds={pointer:3,scroll:2.2};
try{const stored=JSON.parse(localStorage.getItem(speedKey)||'{}');for(const key of ['pointer','scroll'])if(Number.isFinite(stored[key])&&stored[key]>=.5&&stored[key]<=6)speeds[key]=stored[key];}catch{}
for(const key of ['pointer','scroll']){
 const slider=$(key+'-speed'),value=$(key+'-speed-value');
 const render=()=>{slider.value=speeds[key];value.textContent=speeds[key].toFixed(1)+'×';};render();
 slider.addEventListener('input',()=>{speeds[key]=Math.max(.5,Math.min(6,Number(slider.value)));render();try{localStorage.setItem(speedKey,JSON.stringify(speeds));}catch{}});
}
const status=message=>{$('status').textContent=message;};
function renderSaved(){ $('remembered').hidden=!saved;$('saved-name').textContent=saved?.name||'Your computer'; }
renderSaved();
async function api(path,body,credential=token){
 const headers={};if(credential)headers.Authorization='Bearer '+credential;
 if(body!==undefined)headers['Content-Type']='application/json';
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),8000);
 try{const response=await fetch(path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',redirect:'error',signal:controller.signal});
 const value=await response.json();if(!response.ok){const error=Error(value.error||'Connection failed');error.status=response.status;throw error;}return value;}finally{clearTimeout(timeout);}
}
function enqueue(command){
 if(!token)return;
 const last=queue.at(-1),kind=command.type;
 if(last&&last.type===kind&&['move','scroll_pixels'].includes(kind)&&Math.abs(last.dx+command.dx)<=2000&&Math.abs(last.dy+command.dy)<=2000){last.dx+=command.dx;last.dy+=command.dy;}
 else if(last&&kind==='absolute'&&last.type===kind&&last.display===command.display){Object.assign(last,command);}
 else{
  if(queue.length>=64){if(kind==='release'||(kind==='button'&&command.state==='up'))queue=[{type:'release'}];else return;}
  else queue.push(command);
 }
 drain();
}
async function drain(){
 if(sending)return;
 sending=true;
 try{
  while(queue.length&&token){
   const active=token;
   // Preserve order while a slow command occupies the stream. Pending touch
   // samples remain coalesced in the bounded queue until ACKs free a slot.
   while(inputReady&&(inputWaiting.size>=64||inputSocket.bufferedAmount>65536)&&token===active)
    await new Promise(resolve=>setTimeout(resolve,10));
   if(token!==active)break;
   const command=queue.shift();
   try{
    const result=streamCommand(command)?{}:await api('/command',command,active);
    if(token===active){if(result.permissions)permissions=result.permissions;if(result.message)status(result.message);}
   }catch(e){
    if(e.status===403&&token===active)await disconnect();
    if(token===active||!token)status(e.message);
   }
  }
 }finally{sending=false;}
}
function flush(){if(raf)cancelAnimationFrame(raf);raf=0;const command=pending;pending=null;if(command)enqueue(command);}
function schedule(){if(!raf)raf=requestAnimationFrame(()=>{raf=0;const command=pending;pending=null;if(command){enqueue(command);schedule();}});}
function send(command){
 if(!['move','absolute','scroll_pixels'].includes(command.type)){flush();enqueue(command);return;}
 if(!raf){enqueue(command);schedule();return;}
 if(pending&&pending.type===command.type){
  if(command.type==='absolute'&&pending.display===command.display){pending=command;return;}
  if(command.type!=='absolute'&&Math.abs(pending.dx+command.dx)<=2000&&Math.abs(pending.dy+command.dy)<=2000){pending.dx+=command.dx;pending.dy+=command.dy;return;}
 }
 if(pending)enqueue(pending);pending=command;
}
function button(state,name='left'){if(state==='down')buttons.add(name);if(state==='up')buttons.delete(name);send({type:'button',button:name,state});}
function release(){cancelPad();previewDrag=false;flush();buttons.clear();queue=[];enqueue({type:'release'});}
function connectionBusy(value){connecting=value;document.querySelectorAll('#pair-form button,#reconnect,#forget').forEach(b=>b.disabled=value);}
async function closeSession(value){if(!value)return;try{await fetch('/disconnect',{method:'POST',headers:{Authorization:'Bearer '+value,'Content-Type':'application/json'},body:'{}',keepalive:true});}catch{}}
async function connect(path,body){
 if(connecting)return;
 const epoch=++generation;connectionBusy(true);let issued='';
 try{
  const result=await api(path,body,'');issued=result.token;
  if(epoch!==generation){closeSession(issued);return;}
  const details=await api('/info',undefined,issued);
  if(epoch!==generation){closeSession(issued);return;}
  await openInput(issued);
  if(epoch!==generation){closeInput();closeSession(issued);return;}
  token=issued;info=details;permissions=info.permissions||{};
  if(result.remember){saved={...result.remember,name:info.name};try{localStorage.setItem(storageKey,JSON.stringify(saved));}catch{status('Connected, but this browser could not remember the computer.');}}
  $('pairing').hidden=true;$('controls').hidden=false;$('navigation').hidden=false;$('disconnect').hidden=false;
  $('display').replaceChildren(...(info.displays||[]).map(d=>{const o=document.createElement('option');o.value=d.id;o.textContent=`${d.name} · ${d.width} × ${d.height}`;return o;}));
  status(`Connected to ${info.name}`);switchTab('remote');
  clearInterval(heartbeat);heartbeat=setInterval(()=>{if(!document.hidden){send({type:'heartbeat',buttons:[...buttons],status:false});api('/status').then(result=>{if(token===issued)permissions=result.permissions;}).catch(()=>{});}},1000);
 }catch(e){if(epoch===generation)status(e.message);closeSession(issued);}
 finally{if(epoch===generation)connectionBusy(false);}
}
$('pair-form').addEventListener('submit',event=>{
 event.preventDefault();status('Pairing…');
 connect('/pair',{code:$('code').value,device:'Web browser · '+navigator.platform,remember:$('remember').checked});$('code').value='';
});
$('reconnect').onclick=()=>{if(saved){status('Connecting to remembered computer…');connect('/resume',{id:saved.id,secret:saved.secret});}};
$('forget').onclick=async()=>{
 if(!saved||!confirm('Forget this computer in this browser?'))return;
 try{await api('/trusted/forget',{id:saved.id,secret:saved.secret});status('Computer forgotten');}
 catch{status('Forgotten locally. If the computer is offline, revoke this browser from its Remembered phones menu.');}
 localStorage.removeItem(storageKey);saved=null;renderSaved();
};
function disconnectedUI(){
 previewOn=false;if(frameURL){URL.revokeObjectURL(frameURL);frameURL=null;}$('preview').removeAttribute('src');clearInterval(heartbeat);$('preview').hidden=true;$('large-preview').hidden=true;$('pad').hidden=false;$('display').hidden=true;$('preview-toggle').textContent='Enable preview';
 $('pairing').hidden=false;$('controls').hidden=true;$('navigation').hidden=true;$('disconnect').hidden=true;renderSaved();
}
async function disconnect(){
 generation++;connectionBusy(false);release();closeInput();const old=token;token='';queue=[];
 disconnectedUI();status('Disconnected');await closeSession(old);
}
$('disconnect').onclick=disconnect;
function switchTab(next){release();tab=next;document.querySelectorAll('.panel').forEach(p=>p.hidden=p.id!==tab);document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('selected',b.dataset.tab===tab));if(tab==='apps')loadApps();}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
document.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>{if($('live').checked)clearTyping();send({type:'key',key:b.dataset.key});});
document.querySelectorAll('[data-click]').forEach(b=>b.onclick=()=>button('click',b.dataset.click));
document.querySelectorAll('[data-media]').forEach(b=>b.onclick=()=>send({type:'media',action:b.dataset.media,profile:$('profile').value}));
document.querySelectorAll('[data-brightness]').forEach(b=>b.onclick=async()=>{try{status((await api('/command',{type:'brightness',direction:b.dataset.brightness})).message);}catch(e){status(e.message);}});
document.querySelectorAll('[data-power]').forEach(b=>b.onclick=()=>{if(confirm(`${b.dataset.power} the computer? Save any work first.`))send({type:'power',action:b.dataset.power,confirmed:true});});
// Trackpad: leading sample immediately; following movement coalesced at display frames.
// Lock each two-finger gesture to scroll or zoom; sequential pointer events
// must not make a pinch scroll and zoom at the same time.
const touches=new Map();let start=null,last=null,moved=false,multi=false,drag=false,longTimer=null;
let twoFinger=null,twoFingerFrame=0;
function flushTwoFinger(){
 if(twoFingerFrame)cancelAnimationFrame(twoFingerFrame);
 twoFingerFrame=0;
 if(touches.size===2&&twoFinger)moveTwoFinger(centroid());
}
function span(){const p=[...touches.values()];return Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y);}
function beginTwoFinger(){twoFinger={origin:centroid(),span:Math.max(1,span()),zoomSpan:Math.max(1,span()),mode:null};}
function moveTwoFinger(point){
 const distance=Math.max(1,span()),g=twoFinger;
 if(!g)return;
 const translation=Math.hypot(point.x-g.origin.x,point.y-g.origin.y),spread=Math.abs(distance-g.span);
 if(!g.mode){
  if(spread>=12&&spread>translation*1.5)g.mode='zoom';
  else if(translation>=8&&translation>spread*.75)g.mode='scroll';
  else return;
 }
 moved=true;
 if(g.mode==='zoom'){
  const steps=Math.trunc(Math.log(distance/g.zoomSpan)/Math.log(1.15));
  // Bound work for a single event; update baseline to discard pathological jumps.
  for(let i=0;i<Math.min(4,Math.abs(steps));i++)send({type:'key',key:steps>0?'zoom_in':'zoom_out'});
  if(steps)g.zoomSpan=distance;
 }else{
  const dx=(point.x-g.origin.x)*speeds.scroll,dy=(point.y-g.origin.y)*speeds.scroll;
  if(dx||dy)send({type:'scroll_pixels',dx:Math.max(-2000,Math.min(2000,dx)),dy:Math.max(-2000,Math.min(2000,dy))});
  g.origin=point;
 }
}
function centroid(){const values=[...touches.values()];return {x:values.reduce((n,p)=>n+p.x,0)/values.length,y:values.reduce((n,p)=>n+p.y,0)/values.length};}
function cancelPad(){if(twoFingerFrame)cancelAnimationFrame(twoFingerFrame);twoFingerFrame=0;clearTimeout(longTimer);longTimer=null;touches.clear();twoFinger=null;start=last=null;moved=multi=drag=false;}
$('pad').addEventListener('pointerdown',e=>{
 e.preventDefault();$('pad').setPointerCapture(e.pointerId);touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
 if(touches.size===1){start=last=centroid();moved=multi=drag=false;longTimer=setTimeout(()=>{if(touches.size===1&&!moved){drag=true;button('down');try{navigator.vibrate?.(15);}catch{}}},450);}
 else{clearTimeout(longTimer);multi=true;if(drag){button('up');drag=false;}last=centroid();if(touches.size===2)beginTwoFinger();else{twoFinger=null;moved=true;}}
});
$('pad').addEventListener('pointermove',e=>{
 if(!touches.has(e.pointerId))return;e.preventDefault();touches.set(e.pointerId,{x:e.clientX,y:e.clientY});const point=centroid();
 if(Math.abs(point.x-start.x)+Math.abs(point.y-start.y)>7){moved=true;clearTimeout(longTimer);}
 const dx=point.x-last.x,dy=point.y-last.y;
 if(touches.size===2){if(!twoFingerFrame)twoFingerFrame=requestAnimationFrame(flushTwoFinger);}
 else if(!multi)send({type:'move',dx:Math.max(-2000,Math.min(2000,dx*speeds.pointer)),dy:Math.max(-2000,Math.min(2000,dy*speeds.pointer))});
 last=point;
});
for(const kind of ['pointerup','pointercancel'])$('pad').addEventListener(kind,e=>{
 if(!touches.has(e.pointerId))return;e.preventDefault();
 if(kind==='pointercancel'){if(drag)button('up');cancelPad();flush();return;}
 flushTwoFinger();clearTimeout(longTimer);touches.delete(e.pointerId);twoFinger=null;
 if(!touches.size){if(drag)button('up');else if(!moved&&kind==='pointerup')button('click',multi?'right':'left');cancelPad();flush();}
});
$('pad').addEventListener('contextmenu',e=>e.preventDefault());
function clearTyping(){$('typing').value='';typingBefore='';}
$('clear-text').onclick=clearTyping;$('live').onchange=clearTyping;
$('send-text').onclick=()=>{if($('live').checked){status('Live typing already sends each edit. Turn it off to send a whole message.');return;}send({type:'text',text:$('typing').value});clearTyping();};
$('typing').addEventListener('input',()=>{
 const next=$('typing').value;
 if($('live').checked){const a=Array.from(typingBefore),b=Array.from(next);let prefix=0,suffix=0;while(prefix<a.length&&prefix<b.length&&a[prefix]===b[prefix])prefix++;while(suffix<a.length-prefix&&suffix<b.length-prefix&&a[a.length-1-suffix]===b[b.length-1-suffix])suffix++;if(typingBefore!==next)send({type:'text_edit',left:suffix,delete:a.length-prefix-suffix,text:b.slice(prefix,b.length-suffix).join(''),right:suffix});
  // Enter at the end sends the message on the computer; start the next one from an empty field.
  if(next.length===typingBefore.length+1&&next.endsWith('\n')&&next.startsWith(typingBefore)){clearTyping();return;}}
 typingBefore=next;
});
async function loadApps(refresh=false){try{status('Loading computer apps…');apps=(await api(refresh?'/apps?refresh=1':'/apps')).apps;renderApps();status('Computer apps ready');}catch(e){status(e.message);}}
function renderApps(){const q=$('app-search').value.toLocaleLowerCase();const filtered=apps.filter(a=>a.name.toLocaleLowerCase().includes(q));$('app-count').textContent=`${filtered.length} of ${apps.length} apps`;$('app-list').replaceChildren(...filtered.map(a=>{const b=document.createElement('button');b.textContent=a.name;b.onclick=()=>send({type:'launch_app',id:a.id});return b;}));}
$('app-search').oninput=renderApps;$('refresh-apps').onclick=()=>loadApps(true);
$('preview-toggle').onclick=()=>{previewOn=!previewOn;$('preview-toggle').textContent=previewOn?'Hide preview':'Enable preview';$('large-preview').hidden=!previewOn;$('display').hidden=!previewOn;$('preview').hidden=!previewOn;if(previewOn){if(!permissions.screen){send({type:'permission_help',feature:'screen'});status('Enable optional Screen Recording on your Mac for preview.');}frame();}};
let previewDrag=false;
function previewPoint(e){const image=$('preview'),r=image.getBoundingClientRect();const display=info.displays?.find(d=>d.id===Number($('display').value));const iw=display?.width||image.naturalWidth,ih=display?.height||image.naturalHeight;const scale=Math.min(r.width/iw,r.height/ih);const w=iw*scale,h=ih*scale,x=(e.clientX-r.left-(r.width-w)/2)/w,y=(e.clientY-r.top-(r.height-h)/2)/h;if(!w||!h||x<0||x>1||y<0||y>1)return null;return {type:'absolute',display:Number($('display').value),x,y};}
$('preview').onpointerdown=e=>{const point=previewPoint(e);if(!point)return;e.preventDefault();$('preview').setPointerCapture(e.pointerId);previewDrag=true;send(point);button('down');};
$('preview').onpointermove=e=>{if(previewDrag){const point=previewPoint(e);if(point)send(point);}};
for(const kind of ['pointerup','pointercancel'])$('preview').addEventListener(kind,()=>{if(previewDrag)button('up');previewDrag=false;});
async function frame(){
 if(frameBusy||!previewOn||!token)return;
 if(tab!=='remote'||document.hidden||!permissions.screen){setTimeout(frame,500);return;}
 frameBusy=true;
 const started=performance.now(),interval=1000/(previewQuality===0?60:30);
 const active=token,selected=$('display').value;
 let retryDelay=0;
 try{
  const response=await fetch(`/frame?display=${selected}&width=${[800,1280,1600][previewQuality]}&quality=${previewQuality===0?50:65}`,{
   headers:{Authorization:'Bearer '+active},cache:'no-store',redirect:'error'
  });
  if(!response.ok)throw Error((await response.json()).error);
  const url=URL.createObjectURL(await response.blob());
  if(previewOn&&token===active&&$('display').value===selected){
   if(frameURL)URL.revokeObjectURL(frameURL);
   frameURL=url;$('preview').src=url;
  }else URL.revokeObjectURL(url);
 }catch(e){
  status(e.message);retryDelay=500;
 }finally{
  frameBusy=false;
  if(previewOn&&token)setTimeout(frame,Math.max(retryDelay,interval-(performance.now()-started)));
 }
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)release();});
window.addEventListener('pagehide',()=>{
 generation++;connectionBusy(false);closeInput();const old=token;token='';cancelPad();buttons.clear();pending=null;queue=[];
 if(raf)cancelAnimationFrame(raf);raf=0;previewDrag=false;disconnectedUI();closeSession(old);
});
window.addEventListener('pageshow',()=>{if(!token){disconnectedUI();status(saved?'Tap Connect to use your remembered computer.':'Enter the pairing code shown by the computer.');}});

$('pointer-settings').onclick=()=>switchTab('tools');
document.querySelectorAll('[data-launch]').forEach(b=>b.onclick=()=>send({type:'launch',app:b.dataset.launch}));
$('black-screen').onclick=()=>send({type:'text',text:'b'});
$('clipboard-send').onclick=()=>send({type:'clipboard_set',text:$('clipboard-text').value});
$('clipboard-get').onclick=async()=>{try{const result=await api('/command',{type:'clipboard_get'});$('clipboard-text').value=result.text;try{await navigator.clipboard.writeText(result.text);status('Copied to phone');}catch{status('Computer text retrieved. Select it above to copy.');}}catch(e){status(e.message);}};
function renderProfile(){const generic=$('profile').value==='generic';document.querySelector('[data-media="seek_backward"]').textContent=generic?'↶ Seek':'↶ 10s';document.querySelector('[data-media="seek_forward"]').textContent=generic?'Seek ↷':'10s ↷';}
try{const profile=localStorage.getItem('computer_remote_profile');if(['auto','youtube','netflix','vlc','generic'].includes(profile))$('profile').value=profile;}catch{}
$('profile').onchange=()=>{renderProfile();try{localStorage.setItem('computer_remote_profile',$('profile').value);}catch{}};renderProfile();
function appearance(light){document.body.classList.toggle('light',light);$('appearance').textContent=light?'Use dark appearance':'Use light appearance';}
try{appearance(localStorage.getItem('computer_remote_light')==='true');}catch{}
$('appearance').onclick=()=>{const light=!document.body.classList.contains('light');appearance(light);try{localStorage.setItem('computer_remote_light',String(light));}catch{}};
$('display').onchange=()=>{release();$('preview').removeAttribute('src');};

let previewQuality=0;
try{previewQuality=Math.max(0,Math.min(2,Number(localStorage.getItem('computer_remote_preview_quality'))||0));}catch{}
$('preview-quality').value=previewQuality;
$('preview-quality').onchange=()=>{previewQuality=Number($('preview-quality').value);try{localStorage.setItem('computer_remote_preview_quality',String(previewQuality));}catch{}};
$('large-preview').onclick=()=>{release();$('pad').hidden=!$('pad').hidden;$('large-preview').textContent=$('pad').hidden?'Split view':'Large preview';};
