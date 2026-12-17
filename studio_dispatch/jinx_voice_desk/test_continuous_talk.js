'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('ryan_desk.html','utf8').split('<script>')[1].split('</script>')[0];
const elements={}; const element=(id)=>elements[id]??=( {value:'f'.repeat(36),textContent:'', hidden:false, append(){},replaceChildren(){}} );
let scheduled=null, talking=false, micStarts=0, micStops=0, uploads=0, turns=0, firstId=null, attempts=0;
const callbacks={};
class AudioContext {
 async resume(){} async close(){} createMediaStreamSource(){return {connect(){}};}
 createAnalyser(){return {fftSize:32,getFloatTimeDomainData(a){a.fill(talking?.09:0)}};}
}
class MediaRecorder {
 static isTypeSupported(t){return t.includes('webm');}
 constructor(){this.state='inactive';this.mimeType='audio/webm';}
 start(){this.state='recording';}
 stop(){this.state='inactive';this.ondataavailable({data:new Blob([new Uint8Array(2200)])});this.onstop();}
}
const sandbox={Blob,ArrayBuffer,Uint8Array,Float32Array,AudioContext,MediaRecorder,AbortController,URL,setTimeout:(fn,ms)=>setTimeout(fn,ms===800?1:ms),clearTimeout,crypto:require('node:crypto').webcrypto,btoa,
 document:{getElementById:element,createElement:()=>({}),addEventListener:(type,cb)=>{callbacks[type]=cb}},
 navigator:{mediaDevices:{getUserMedia:async()=>{micStarts++;return {getTracks:()=>[{stop(){micStops++;}}]}}}},
 requestAnimationFrame:callback=>{scheduled=callback;return 1;}, cancelAnimationFrame:()=>{scheduled=null;},addEventListener:()=>{},
 fetch:async (p,opts)=>{
 if(p==='/turn'){const {id}=JSON.parse(opts.body);attempts++;if(attempts===1){firstId=id;throw new TypeError('link interrupted');}if(attempts===2)assert.equal(id,firstId);}
 return {ok:true,json:async()=>{
  if(p==='/status')return {openai_configured:true};
  if(p==='/history')return {history:[]};
  if(p==='/transcribe'){assert.ok(JSON.parse(opts.body).audio);uploads++;return {text:'Voice input '+uploads};}
  if(p==='/turn'){assert.equal(JSON.parse(opts.body).listen,true);turns++;return {text:'Fixture reply '+turns};}
 }};},
};
(async()=>{
 vm.runInNewContext(source,sandbox);
 await element('unlock').onsubmit({preventDefault(){}});
 await element('mic').onclick();
 assert.equal(micStarts,1);
 for(let i=0;i<2;i++){
  talking=true;scheduled(2500*i+100);
  talking=false;scheduled(2500*i+1200);
  for(let wait=0;wait<100&&element('state').textContent!=='Listening again…';wait++)await new Promise(r=>setTimeout(r,10));
  assert.equal(element('state').textContent,'Listening again…');
  assert.equal(turns,i+1);
 }
 assert.equal(turns,2);assert.equal(attempts,3);assert.equal(uploads,2);assert.equal(micStarts,1);
 sandbox.document.hidden=true;callbacks.visibilitychange();assert.equal(micStops,1);assert.equal(scheduled,null);
 console.log('TALK_LOOP_PASS one start, two spoken turns, recovers one dropped request with the same ID, releases mic when desk is hidden (simulated input/provider)');
})().catch(e=>{console.error(e);process.exit(1)});
