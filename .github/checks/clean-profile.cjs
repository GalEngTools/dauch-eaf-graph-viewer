
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const scratch = path.resolve('outputs/clean-acceptance');
fs.mkdirSync(scratch,{recursive:true});
const client = process.env.EAF_TEST_BROWSER;
if (!client) throw Error('Browser path is required');
const engine = process.env.EAF_HISTORY_ENGINE || path.resolve('outputs/graph-extracted-release/Dauch EAF Graph Viewer/engine/EAFGraphEngine.exe');
const fixtures = ['legacy','visualkb'].map(name=>path.join(scratch,name+'.rph'));
async function until(check, name, timeout=45000){
 const end = Date.now()+timeout;
 while(Date.now()<end){
  const value = await check();
  if(value) return value;
  await delay(120);
 }
 throw Error('Timed out: '+name);
}
function connect(url){
 return new Promise((resolve,reject)=>{
  const ws=new WebSocket(url); let next=0;
  const pending=new Map(), exceptions=[];
  const command=(method,params={})=>new Promise((accept,deny)=>{
   const id=++next; pending.set(id,{accept,deny});
   ws.send(JSON.stringify({id,method,params}));
  });
  ws.addEventListener('open',()=>resolve({ws,command,exceptions}));
  ws.addEventListener('error',reject);
  ws.addEventListener('message',event=>{
   const data=JSON.parse(event.data);
   const callback=pending.get(data.id);
   if(callback){
    pending.delete(data.id);
    if(data.error) callback.deny(Error(data.error.message));
    else callback.accept(data.result);
   }
   if(data.method==='Runtime.exceptionThrown')exceptions.push(data.params.exceptionDetails.text);
  });
 });
}
(async()=>{
 let eaf, edge, ws;
 try{
  const settings=fs.mkdtempSync(path.join(scratch,'settings-'));
  const profile=fs.mkdtempSync(path.join(scratch,'edge-'));
  const downloads=fs.mkdtempSync(path.join(scratch,'downloads-'));
  eaf=spawn(engine,['--no-browser','--views',settings],{windowsHide:true});
  let output='';
  eaf.stdout.on('data',part=>output+=part);
  const base=await until(()=>output.match(/http:\/\/127\.0\.0\.1:\d+\/[^\s]+/)?.[0],'engine startup');
  const normalize = html => html.replace(/\r\n/g, '\n');
  assert.ok(normalize(await (await fetch(base)).text()) === normalize(fs.readFileSync('viewer.html','utf8')),
            'Packaged viewer HTML differs from this checkout');
  edge=spawn(client,['--headless=new','--no-first-run','--disable-gpu','--remote-debugging-port=0','--window-size=1280,900','--user-data-dir='+profile,'about:blank'],{stdio:'ignore',windowsHide:true});
  const portFile=path.join(profile,'DevToolsActivePort');
  const port=await until(()=>{try{return fs.readFileSync(portFile,'utf8').split('\n')[0];}catch(error){if(!['ENOENT','EBUSY'].includes(error.code))throw error;}},'headless browser connection');
  const tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  const connection=await connect(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
  ws=connection.ws;
  const {command,exceptions}=connection;
  const expr=async expression=>{
   const result=await command('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
   if(result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);
   return result.result.value;
  };
  await command('Runtime.enable');
  await command('Page.enable');
  await command('Page.setDownloadBehavior',{behavior:'allow',downloadPath:downloads});
  await command('Page.navigate',{url:base});
  const waitFor=(check,name)=>until(()=>expr(check),name);


  const byId = id => 'document.getElementById(' + JSON.stringify(id) + ')';
  const click = id => expr(byId(id) + '.click()');
  const select = (id, value) => expr('(()=>{const element='+byId(id)+';element.value='+JSON.stringify(value)+';element.dispatchEvent(new Event("change",{bubbles:true}));})()');
  const labels = "Array.from(document.querySelectorAll('#fileList label')).map(label=>label.title)";
  const upload = async () => {
   await waitFor("document.getElementById('filesInput') && typeof state !== 'undefined' && Array.isArray(state.views)", 'viewer initialized');
   const dom=await command('DOM.getDocument');
   const input=await command('DOM.querySelector',{nodeId:dom.root.nodeId,selector:'#filesInput'});
   await command('DOM.setFileInputFiles',{nodeId:input.nodeId,files:fixtures});
   await waitFor(labels+'.length===2','legacy and VisualKB loaded from the browser input');
   const titles=await expr(labels);
   assert.ok(titles.some(title=>title.startsWith('Legacy RPH ·')));
   assert.ok(titles.some(title=>title.startsWith('VisualKB RPH ·')));
  };
  await waitFor("document.getElementById('saved')?.options.length >= 1 && typeof state !== 'undefined' && state.presets.length > 0",'viewer state initialized');
  assert.equal(await expr(labels+'.length'),0);
  assert.equal(await expr("document.getElementById('saved').options.length"),1);
  await upload();
  await click('clear');
  await expr("document.querySelector('[aria-label=\"Plot Response on Y\"]').click()");
  await select('mode','overlay');
  await select('chart','both');
  const traces = "document.querySelector('#plot').data.map(trace=>({name:trace.name,y:Array.from(trace.y)}))";
  const twoTraces = "document.querySelector('#plot').data?.length===2 && document.querySelector('#plot').style.visibility==='visible'";
  await waitFor(twoTraces,'first overlay');
  const before=await expr(traces);
  assert.deepEqual(before.map(trace=>trace.y.length),[8,8]);
  await expr("document.getElementById('viewname').value='Clean profile acceptance'");
  await click('save');
  await waitFor("document.querySelector('#message').textContent.includes('Saved') && Array.from(document.querySelector('#saved').options).some(o=>o.text==='Clean profile acceptance')",'saved view acknowledged');
  console.log('PASS: empty browser/app profiles, file input loaded both RPH layouts, 2 plotted traces, named view saved.');

  const exited=new Promise(resolve=>eaf.once('exit',resolve));
  eaf.kill();
  await exited;
  eaf=spawn(engine,['--no-browser','--views',settings],{windowsHide:true});
  let nextOutput='';
  eaf.stdout.on('data',part=>nextOutput+=part);
  const reopened=await until(()=>nextOutput.match(/http:\/\/127\.0\.0\.1:\d+\/[^\s]+/)?.[0],'restarted engine');
  assert.notEqual(reopened,base);
  await command('Page.navigate',{url:reopened});
  await waitFor("Array.from(document.querySelector('#saved')?.options??[]).some(o=>o.text==='Clean profile acceptance')",'saved view loaded after application restart');
  await waitFor("document.getElementById('saved')?.options.length >= 1 && typeof state !== 'undefined' && state.presets.length > 0",'viewer state initialized');
  assert.equal(await expr(labels+'.length'),0);
  await upload();
  await expr("(()=>{const select=document.querySelector('#saved');select.value=[...select.options].find(o=>o.text==='Clean profile acceptance').value;select.dispatchEvent(new Event('change'));})()");
  await waitFor(twoTraces,'reopened overlay');
  assert.deepEqual(await expr(traces),before);
  assert.equal(await expr(byId('mode')+'.value'),'overlay');
  assert.equal(await expr(byId('chart')+'.value'),'both');
  console.log('PASS: restarted the packaged engine, reopened the saved view in browser, and matched both traces and chart settings.');

  const download = (extension) => until(()=>{
   const name=fs.readdirSync(downloads).find(name=>name.toLowerCase().endsWith(extension));
   return name && path.join(downloads,name);
  },extension+' download');
  await expr("document.querySelector('#chartAppearance summary').click()");
  await waitFor("!document.querySelector('#downloadChart').disabled",'PNG button ready');
  await select('imageScale','1');
  await click('downloadChart');
  const image=fs.readFileSync(await download('.png'));
  assert.equal(image.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  await expr("document.querySelector('#samplePanel summary').click()");
  await waitFor("!document.querySelector('#sampleExport').disabled && document.querySelector('#sampleRows').rows.length===16",'CSV preview ready');
  await click('sampleExport');
  const csv=fs.readFileSync(await download('.csv'),'utf8');
  assert.match(csv,/legacy\.rph/i);
  assert.match(csv,/visualkb\.rph/i);
  assert.match(csv,/Response/i);
  await click('export');
  const view=JSON.parse(fs.readFileSync(await download('.json'),'utf8'));
  assert.equal(view.name,'Clean profile acceptance');
  assert.equal(view.mode,'overlay');
  assert.equal(view.chart,'both');
  assert.deepEqual(exceptions,[]);
  console.log('PASS: chart PNG, sample CSV and saved-view JSON downloads opened and verified; no uncaught page errors.'); } finally {
  ws?.close();
  edge?.kill();
  eaf?.kill();
 }
})().catch(error=>{console.error(error);process.exitCode=1;});
