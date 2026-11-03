// Exercise the actual preview loop with a deterministic clock and transport.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('companion/web/app.js', 'utf8');
const loop = source.slice(source.indexOf('async function frame(){'), source.indexOf("document.addEventListener('visibilitychange'"));
async function check(duration, quality, expected, failure=false) {
  let now = 0;
  const delays = [];
  const context = {
    frameBusy:false, previewOn:true, token:'test', tab:'remote', document:{hidden:false},
    permissions:{screen:true}, previewQuality:quality, frameURL:null,
    performance:{now:()=>now}, $:()=>({value:'1'}), status:()=>{},
    URL:{createObjectURL:()=> 'blob:test', revokeObjectURL:()=>{}},
    setTimeout:(_,delay)=>delays.push(delay),
    fetch:async()=>{now+=duration;if(failure)throw Error('offline');return {ok:true,blob:async()=>({})};}
  };
  vm.createContext(context);
  vm.runInContext(loop, context);
  await vm.runInContext('frame()', context);
  assert.ok(Math.abs(delays[0]-expected)<.01, `duration=${duration}, quality=${quality}: delay=${delays[0]}, expected=${expected}`);
}
(async()=>{
  await check(18,0,0);
  await check(5,0,1000/60-5);
  await check(18,1,1000/30-18);
  await check(1,0,500,true);
  console.log('PASS: preview pacing accounts for completed request time');
})().catch(error=>{console.error(error);process.exitCode=1;});
