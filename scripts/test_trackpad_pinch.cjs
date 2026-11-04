const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('companion/web/app.js','utf8');
function setup(){
 const events=[],handlers={};let frame=null;const pad={addEventListener:(n,f)=>handlers[n]=f,setPointerCapture:()=>{}};
 const ctx={$:()=>pad,send:v=>events.push(v),button:(state,button='left')=>events.push({type:'button',state,button}),flush:()=>{},speeds:{pointer:3,scroll:2},setTimeout:()=>1,clearTimeout:()=>{},requestAnimationFrame:fn=>{frame=fn;return 1;},cancelAnimationFrame:()=>{frame=null;},navigator:{}};
 vm.createContext(ctx);vm.runInContext(source.slice(source.indexOf('const touches='),source.indexOf('function clearTyping()')),ctx);
 const fire=(type,id,x,y)=>handlers[type]({pointerId:id,clientX:x,clientY:y,preventDefault(){}});
 fire('pointerdown',1,100,100);fire('pointerdown',2,200,100);
 return {events,fire,tick(){const next=frame;frame=null;next?.();}};
}
let s=setup();s.fire('pointermove',1,80,100);s.fire('pointermove',2,220,100);s.tick();
assert(s.events.some(e=>e.key==='zoom_in'),'spreading two fingers must zoom in');
assert(!s.events.some(e=>e.type==='scroll_pixels'),'pinch must not also scroll');
s.fire('pointerup',1,80,100);s.fire('pointerup',2,220,100);
assert(!s.events.some(e=>e.type==='button'),'pinch release must not click');
s=setup();s.fire('pointermove',1,120,100);s.fire('pointermove',2,180,100);s.tick();
assert(s.events.some(e=>e.key==='zoom_out'),'pinching must zoom out');
s=setup();for(let y=104;y<=124;y+=4){s.fire('pointermove',1,100,y);s.fire('pointermove',2,200,y);s.tick();}
assert(s.events.some(e=>e.type==='scroll_pixels'),'parallel fingers must scroll');assert(!s.events.some(e=>e.type==='key'));
s=setup();s.fire('pointerup',1,100,100);s.fire('pointerup',2,200,100);
assert.equal(s.events.at(-1).button,'right','two-finger tap must remain a right click');
s=setup();s.fire('pointermove',1,120,100);s.fire('pointermove',2,220,100);s.tick();
assert(s.events.some(e=>e.type==='scroll_pixels'),'fast parallel horizontal fingers must scroll');assert(!s.events.some(e=>e.type==='key'));
s=setup();s.fire('pointercancel',1,100,100);s.fire('pointerup',2,200,100);s.tick();assert.equal(s.events.length,0,'cancelled touch must not right-click');
console.log('PASS pinch in/out, scroll discrimination, no pinch click, two-finger tap');
