const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('companion/web/app.js','utf8');
const fn=source.slice(source.indexOf('function previewPoint('),source.indexOf("$('preview').onpointerdown"));
const context={info:{displays:[{id:1,width:1440,height:900}]},$:id=>id==='display'?{value:'1'}:{naturalWidth:0,naturalHeight:0,getBoundingClientRect:()=>({left:0,top:0,width:400,height:300})}};
vm.createContext(context);vm.runInContext(fn,context);
const point=vm.runInContext('previewPoint({clientX:200,clientY:150})',context);
assert.ok(point,'Frame replacement must not disable preview gestures');assert.equal(point.x,.5);assert.equal(point.y,.5);
console.log('PASS: preview coordinates remain valid during image replacement');
