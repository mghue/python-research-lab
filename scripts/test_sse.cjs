// Run with node scripts/test_sse.cjs. Tests the parser used in the HTML itself.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync(require('node:path').join(__dirname,'../static/index.html'),'utf8');
const parser=html.split('// BEGIN SSE PARSER')[1].split('// END SSE PARSER')[0];
const context={};vm.createContext(context);vm.runInContext(parser+';this.Parser=SSEParser',context);
const payload=': heartbeat\r\n\r\nevent: token\r\ndata: {"text":"Hello π"}\r\n\r\nevent: done\ndata: {"status":"ok"}\n\n';
// Every possible split, including between CR/LF and in UTF-8 multibyte characters.
const bytes=new TextEncoder().encode(payload);
for(let i=0;i<=bytes.length;i++){
  const events=[],p=new context.Parser((event,data)=>events.push([event,data]));const decoder=new TextDecoder();
  p.feed(decoder.decode(bytes.slice(0,i),{stream:true}));p.feed(decoder.decode(bytes.slice(i),{stream:true}));p.feed(decoder.decode(),true);
  assert.equal(events.length,2);assert.equal(events[0][0],'token');assert.equal(events[0][1].text,'Hello π');assert.equal(events[1][1].status,'ok');
}
let events=[],p=new context.Parser((e,d)=>events.push([e,d]));
for(const byte of bytes)p.feed(new TextDecoder().decode(Uint8Array.of(byte))); // ASCII framing preserved; Unicode separately checked above.
p.feed('',true);assert.equal(events.length,2);
events=[];p=new context.Parser((e,d)=>events.push([e,d]));p.feed('event: done\ndata: {"a":\ndata: 1}\n\n');assert.equal(events[0][1].a,1);
console.log('SSE parser passed all '+(bytes.length+1)+' split boundaries, heartbeat, CRLF, multiline data, UTF-8, and EOF checks.');
