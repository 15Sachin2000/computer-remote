const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('companion/web/app.js','utf8');
const code=source.slice(source.indexOf('let inputSocket='),source.indexOf("const storageKey="));
function setup(){
 let now=0,next=0,disconnected=0;const timers=new Map();
 const ctx={performance:{now:()=>now},document:{hidden:false},token:'test',status:()=>{},disconnect:()=>disconnected++,
  setTimeout:(fn,delay)=>{const id=++next;timers.set(id,{fn,at:now+delay});return id;},clearTimeout:id=>timers.delete(id)};
 vm.createContext(ctx);vm.runInContext(code,ctx);
 vm.runInContext('inputSocket={bufferedAmount:0,send:()=>{}};inputReady=true;',ctx);
 return {run:code=>vm.runInContext(code,ctx),get disconnected(){return disconnected;},advance(ms){const end=now+ms;while(true){const due=[...timers].filter(([,t])=>t.at<=end).sort((a,b)=>a[1].at-b[1].at)[0];if(!due)break;now=due[1].at;timers.delete(due[0]);due[1].fn();}now=end;}};
}
const idle=setup();idle.advance(60000);assert.equal(idle.disconnected,0);
const slow=setup();slow.run("streamCommand({type:'power'})");slow.advance(6000);assert.equal(slow.disconnected,0);slow.advance(25000);assert.equal(slow.disconnected,1,'A missing ACK must be detected without another command');
const progress=setup();progress.run("streamCommand({type:'move'});streamCommand({type:'release'})");progress.advance(20000);progress.run('inputWaiting.delete(1);armInputWatchdog()');progress.advance(15000);assert.equal(progress.disconnected,0);progress.run('inputWaiting.delete(2);armInputWatchdog()');progress.advance(60000);assert.equal(progress.disconnected,0);
const hidden=setup();hidden.run("document.hidden=true;streamCommand({type:'release'})");hidden.advance(35000);assert.equal(hidden.disconnected,0);
console.log('PASS: input watchdog allows slow work, resets on progress, and detects missing ACKs without another tap');
(async()=>{
 const backpressure=setup();
 backpressure.run("var sending=false,queue=[{type:'release'}];inputId=64;for(let i=1;i<=64;i++)inputWaiting.set(i,true)");
 const drain=source.slice(source.indexOf('async function drain(){'),source.indexOf('function flush()'));
 const waiting=backpressure.run(drain+'\ndrain()');
 assert.equal(backpressure.run('queue.length'),1,'A full window must leave work queued');
 assert.equal(backpressure.disconnected,0);
 backpressure.run('inputWaiting.delete(1)');backpressure.advance(10);await waiting;
 assert.equal(backpressure.run('queue.length'),0);
 assert.equal(backpressure.run('inputWaiting.has(65)'),true);
 assert.equal(backpressure.disconnected,0);
 console.log('PASS: full input window waits for ACK capacity instead of disconnecting');
})().catch(error=>{console.error(error);process.exitCode=1;});
