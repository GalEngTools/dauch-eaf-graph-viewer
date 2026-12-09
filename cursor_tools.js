/* Coordinate math and up-to-ten pins. Pins belong to the current recordings and
 * axis definitions, not to reusable view presets. No sample values are invented. */
(function(root,factory){
 const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EafCursor=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const Y_AXES={
  left:{ref:'y',layout:'yaxis',side:'left',label:'Y left',option:'Y-L'},
  right:{ref:'y2',layout:'yaxis2',side:'right',label:'Y right',option:'Y-R'},
  left2:{ref:'y3',layout:'yaxis3',side:'left',label:'Y left 2',option:'Y-L2'},
  right2:{ref:'y4',layout:'yaxis4',side:'right',label:'Y right 2',option:'Y-R2'},
 };
 const axes=Object.entries(Y_AXES);
 const pinLimit=10;
 const DOUBLE_CLICK_DELAY=500;
 function numeric(axis,value){
  if(axis.type!=='date')return Number(value);
  if(typeof value==='number')return value;
  const text=String(value).replace(' ','T');
  const timestamp=Date.parse(/[zZ]$|[+-]\d\d:\d\d$/.test(text)?text:text+'Z');
  // Plotly date ranges can carry fractions of a millisecond after zooming.
  const subMillisecond=text.match(/\.\d{3}(\d+)/)?.[1];
  return subMillisecond?timestamp+Number('0.'+subMillisecond):timestamp;
 }
 function axisValue(axis,fraction){const a=numeric(axis,axis.range[0]),b=numeric(axis,axis.range[1]);return a+(b-a)*fraction;}
 function axisFraction(axis,value){const a=numeric(axis,axis.range[0]),b=numeric(axis,axis.range[1]);return b===a?NaN:(value-a)/(b-a);}
 function number(value){
  if(!Number.isFinite(value))return '—';
  const rounded=Number(value.toPrecision(7));
  // Fixed-point labels can round small nonzero coordinates and deltas to zero.
  if(value!==0&&Math.abs(value)<1e-6)return rounded.toExponential();
  return rounded.toLocaleString('en-US',{maximumFractionDigits:8});
 }
 function time(value,type){return type==='date'?new Date(value).toISOString().replace('T',' ').replace('Z',' UTC'):number(value)+(type==='signal'?'':' min');}
 function xLabel(point){return point.type==='signal'?'X ('+point.xLabel+')':point.type==='aligned'?'Aligned time':'Time';}
 function yReadout(point){
  return axes.filter(([key,axis])=>key===axis.side||Number.isFinite(point[key]))
   .map(([key,axis])=>axis.label+': '+number(point[key])).join('  |  ');
 }
 function annotationSummary(points){
  const [first,last]=points;
  if(!last)return xLabel(first)+': '+time(first.x,first.type)+'  |  '+yReadout(first);
  const dx=last.x-first.x;
  const horizontal=first.type==='date'?number(dx/1000)+' s':number(dx)+(first.type==='signal'?'':' min');
  return ['Δ'+(first.type==='signal'?xLabel(first):'Time')+': '+horizontal,...axes.filter(([key])=>Number.isFinite(first[key])&&Number.isFinite(last[key]))
   .map(([key,axis])=>'Δ'+axis.label+': '+number(last[key]-first[key]))].join('  |  ');
 }
 class PinStore{
  constructor(){this.pins=[];this.active=null;this.context=null;}
  setContext(context){const changed=this.context!==null&&this.context!==context;this.context=context;if(changed)this.clear();return changed;}
  add(point){
   if(this.pins.length>=pinLimit)return null;
   if(!Number.isFinite(point.x)||!axes.some(([key])=>Number.isFinite(point[key])))return null;
   const id=Array.from({length:pinLimit},(_,i)=>i+1).find(n=>!this.pins.some(p=>p.id===n));
   const pin=Object.freeze({...point,id});this.pins.push(pin);this.active=id;return pin;
  }
  restore(points){
   const fields=['x','type','xLabel','anchor',...axes.map(([key])=>key)];
   const samePoint=(first,second)=>fields.every(key=>(first[key]??null)===(second[key]??null));
   const missing=[];
   for(const point of points){
    if(!this.pins.some(pin=>samePoint(pin,point))&&!missing.some(pin=>samePoint(pin,point)))missing.push(point);
   }
   if(this.pins.length+missing.length>pinLimit)return false;
   for(const point of missing)this.add(point);
   this.active=this.pins.find(pin=>samePoint(pin,points.at(-1))).id;
   return true;
  }
  remove(id){this.pins=this.pins.filter(p=>p.id!==id);if(this.active===id)this.active=this.pins.at(-1)?.id??null;}
  clear(){this.pins=[];this.active=null;}
 }
 // A delayed single click lets Plotly keep its double-click reset gesture.
 class ClickTracker{
  constructor(add,delay=DOUBLE_CLICK_DELAY,timer=(fn,ms)=>setTimeout(fn,ms),cancel=id=>clearTimeout(id)){this.add=add;this.delay=delay;this.timer=timer;this.cancelTimer=cancel;this.start=null;this.pending=null;this.pendingValue=null;}
  cancel(){if(this.pending!==null)this.cancelTimer(this.pending);this.pending=null;this.pendingValue=null;this.start=null;}
  commit(){const value=this.pendingValue;if(this.pending!==null)this.cancelTimer(this.pending);this.pending=null;this.pendingValue=null;if(value)this.add(value.point,value.context);}
  down(event,point,context){if(event.button!==0)return;
   // A second click at a different position is another pin, not a reset gesture.
   if(this.pendingValue&&Math.hypot(event.clientX-this.pendingValue.x,event.clientY-this.pendingValue.y)>4)this.commit();
   if(event.detail>1){this.cancel();return;}this.start=point?{x:event.clientX,y:event.clientY,point,context,moved:false}:null;}
  move(event){if(this.start&&Math.hypot(event.clientX-this.start.x,event.clientY-this.start.y)>4)this.start.moved=true;}
  up(event,context){const start=this.start;this.start=null;if(event.button!==0||!start||start.moved||context!==start.context||Math.hypot(event.clientX-start.x,event.clientY-start.y)>4)return;
   if(this.pending!==null)this.cancelTimer(this.pending);
   this.pendingValue=start;this.pending=this.timer(()=>this.commit(),this.delay);
  }
 }
 function mount(gd,resize,request){
  const $=id=>document.getElementById(id),store=new PinStore();
  let pointer=null,frame=0,enabled=false,bound=false,axisInfo={kind:'elapsed',label:''};
  const create=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  function geometry(){
   const l=gd._fullLayout;if(!l?.xaxis||!l.width||!l.height)return null;
   // The card can be taller than Plotly's canvas after legend autosizing.
   const canvas=gd.querySelector('.svg-container')??gd;
   const rect=canvas.getBoundingClientRect(),sx=rect.width/l.width,sy=rect.height/l.height;
   const rendered=new Set(gd.data?.map(trace=>trace.yaxis||'y'));
   const y={};
   for(const [key,{ref,layout}] of axes){
    const scale=l[layout];
    if(rendered.has(ref)&&scale?._length>0)y[key]={scale,top:scale._offset*sy,height:scale._length*sy};
   }
   const panels=Object.values(y);
   if(!panels.length)return null;
   const top=Math.min(...panels.map(panel=>panel.top));
   const bottom=Math.max(...panels.map(panel=>panel.top+panel.height));
   return {l,rect,y,left:l.xaxis._offset*sx,top,width:l.xaxis._length*sx,height:bottom-top};
  }
  function visible(axis){return gd.data?.some(t=>(t.yaxis||'y')===axis&&t.visible!==false&&t.visible!=='legendonly');}
  function capture(point){
   const g=geometry();if(!enabled||!g||!point)return null;
   const px=point.x-g.rect.left,py=point.y-g.rect.top,fx=(px-g.left)/g.width;
   if(fx<0||fx>1||!Number.isFinite(fx))return null;
   const values={};
   for(const [key,axis] of axes){
    const panel=g.y[key];
    values[key]=inY(panel,py,0)&&visible(axis.ref)?axisValue(panel.scale,1-(py-panel.top)/panel.height):null;
   }
   const anchor=axes.find(([key])=>Number.isFinite(values[key]))?.[0];
   if(!anchor)return null;
   return {x:axisValue(g.l.xaxis,fx),...values,type:['signal','aligned'].includes(axisInfo.kind)?axisInfo.kind:g.l.xaxis.type,xLabel:axisInfo.label,anchor};
  }
  function yPixel(g,point,key){const panel=g.y[key];return panel&&Number.isFinite(point[key])?panel.top+(1-axisFraction(panel.scale,point[key]))*panel.height:NaN;}
  function inY(panel,y,padding=0.5){return !!panel&&Number.isFinite(y)&&y>=panel.top-padding&&y<=panel.top+panel.height+padding;}
  function hide(){ $('cursorOverlay').hidden=true;$('cursorReadout').textContent='Move to read coordinates · click to pin (up to 10).'; }
  let annotationRevision=0,listedContext=null,savingAnnotation=false;
  const annotationStatus=text=>$('annotationStatus').textContent=text;
  function updateAnnotationForm(){
   for(const [id,placeholder] of [['annotationStart','Choose a pin'],['annotationEnd','No end pin']]){
    const select=$(id),previous=select.value;
    select.replaceChildren(new Option(placeholder,''),...store.pins.map(pin=>new Option('P'+pin.id,pin.id)));
    select.value=store.pins.some(pin=>String(pin.id)===previous)?previous:'';
   }
   $('saveAnnotation').disabled=!enabled||!store.pins.length||savingAnnotation;
  }
  function showAnnotation(points){
   if(!store.restore(points)){
    annotationStatus('Clear some temporary pins before showing this item.');
    return;
   }
   annotationStatus('');
   renderTable();schedule();
  }
  async function loadAnnotations(){
   const context=store.context,revision=++annotationRevision;
   const list=$('annotationList');
   listedContext=null;
   list.replaceChildren();
   if(!enabled||!$('annotations').open)return;
   annotationStatus('Loading saved items…');
   try{
    const entries=await request('annotations',{context});
    if(revision!==annotationRevision||context!==store.context)return;
    listedContext=context;
    annotationStatus(entries.length?'':'No saved items for this chart.');
    for(const entry of entries){
     const row=create('li',undefined,'annotation-entry');
     const actions=create('div',undefined,'row');
     const show=create('button','Show');
     show.setAttribute('aria-label','Show '+entry.label);
     show.onclick=()=>{if(enabled&&context===store.context)showAnnotation(entry.points);};
     const remove=create('button','Remove');
     remove.setAttribute('aria-label','Remove '+entry.label);
     remove.onclick=async()=>{
      if(!enabled||context!==store.context||!confirm('Remove saved item “'+entry.label+'”?'))return;
      try{
       await request('remove-annotation',{context,id:entry.id});
       if(context===store.context)await loadAnnotations();
      }catch(error){if(context===store.context)annotationStatus(error.message);}
     };
     actions.append(show,remove);
     row.append(create('strong',entry.label),create('div',annotationSummary(entry.points),'muted'),actions);
     list.append(row);
    }
   }catch(error){
    if(revision===annotationRevision&&context===store.context)annotationStatus(error.message);
   }
  }
  function renderTable(){
   $('pinCount').textContent=store.pins.length+' / 10';$('pinList').replaceChildren();
   $('clearPins').disabled=!store.pins.length;$('liveCursor').disabled=store.active===null;
   for(const pin of store.pins){
    const row=create('div',undefined,'pin-row'+(store.active===pin.id?' active':''));
    const select=create('button',`P${pin.id} · ${xLabel(pin)}: ${time(pin.x,pin.type)}\n${yReadout(pin)}`,'pin-select');
    select.title='Show pinned crosshair P'+pin.id;select.onclick=()=>{store.active=pin.id;renderTable();schedule();};
    const remove=create('button','×','pin-remove');remove.setAttribute('aria-label','Remove pin '+pin.id);remove.onclick=()=>{store.remove(pin.id);$('pinNotice').textContent='';renderTable();schedule();};
    row.append(select,remove);$('pinList').append(row);
   }
   updateAnnotationForm();
  }
  function drawPins(g){
   $('pinMarkers').replaceChildren();if(!enabled||!g)return;
   for(const pin of store.pins){
    const fx=axisFraction(g.l.xaxis,pin.x),py=yPixel(g,pin,pin.anchor);if(fx<0||fx>1||!Number.isFinite(fx))continue;
    const px=g.left+fx*g.width,line=create('div',undefined,'pin-v'+(store.active===pin.id?' active':''));
    Object.assign(line.style,{left:px+'px',top:g.top+'px',height:g.height+'px'});$('pinMarkers').append(line);
    if(inY(g.y[pin.anchor],py)){const dot=create('div','P'+pin.id,'pin-dot'+(store.active===pin.id?' active':''));Object.assign(dot.style,{left:px+'px',top:py+'px'});$('pinMarkers').append(dot);}
   }
  }
  function draw(){
   frame=0;const g=geometry();drawPins(g);const pin=store.pins.find(p=>p.id===store.active),point=pin||capture(pointer);
   if(!enabled||!g||!point){hide();return;}
   const fx=axisFraction(g.l.xaxis,point.x),px=g.left+fx*g.width,yl=yPixel(g,point,'left'),yr=yPixel(g,point,'right');
   const anchor=yPixel(g,point,point.anchor),timeText=time(point.x,point.type);
   $('cursorReadout').textContent=`${pin?'Pinned P'+pin.id:'Cursor'} · ${xLabel(point)}: ${timeText}  |  ${yReadout(point)}`;
   if(!Number.isFinite(fx)||fx<0||fx>1||!inY(g.y[point.anchor],anchor)){
    $('cursorOverlay').hidden=true;$('cursorReadout').textContent+=' · Outside current zoom';return;
   }
   $('cursorOverlay').hidden=false;
   Object.assign($('cursorVertical').style,{left:px+'px',top:g.top+'px',height:g.height+'px'});
   Object.assign($('cursorHorizontal').style,{left:g.left+'px',top:anchor+'px',width:g.width+'px'});
   // Independently zoomed left/right axes can put the two captured values at
   // different heights. Position each label on its own actual scale.
   for(const [side,py] of [['Left',yl],['Right',yr]]){
    const key=side.toLowerCase(),n=$('cursor'+side);n.hidden=!inY(g.y[key],py);n.textContent=number(point[key]);
    Object.assign(n.style,{left:(side==='Left'?g.left-3:g.left+g.width+3)+'px',top:py+'px'});
   }
   const extra=axes.filter(([key])=>key!==point.anchor).map(([key])=>[g.y[key],yPixel(g,point,key)])
    .find(([panel,y])=>inY(panel,y)&&Math.abs(y-anchor)>=1)?.[1];
   $('cursorOtherHorizontal').hidden=extra===undefined;
   Object.assign($('cursorOtherHorizontal').style,{left:g.left+'px',top:(extra??anchor)+'px',width:g.width+'px'});
   $('cursorTime').textContent=(pin?'P'+pin.id+' · ':'')+(point.type==='signal'?'X: ':'')+timeText;const half=$('cursorTime').offsetWidth/2;
   Object.assign($('cursorTime').style,{left:Math.max(half,Math.min(g.rect.width-half,px))+'px',top:(g.top+g.height+2)+'px'});
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(draw);}
  const clicks=new ClickTracker((point,context)=>{
   if(!enabled||context!==store.context)return;
   if(!store.add(point)){$('pinNotice').textContent='10 pins reached. Remove one or clear pins to add another.';return;}
   $('pinNotice').textContent='Pinned coordinates stay fixed while you zoom.';renderTable();schedule();
  });
  function bind(){
   if(bound)return;bound=true;
   gd.addEventListener('mousedown',e=>{
    if(e.target.closest('.modebar'))return;
    if(e.button===0&&e.detail===1&&e.target.closest('.nsewdrag')){
     // Plotly counts presses by time alone. A new browser click starts a new sequence.
     gd._mouseDownTime=0;
    }
    clicks.down(e,capture({x:e.clientX,y:e.clientY}),store.context);
   },true);
   // Plotly places a temporary drag cover outside the chart. Window capture
   // observes release there, while movement threshold separates clicks/drags.
   window.addEventListener('mousemove',e=>clicks.move(e),true);
   window.addEventListener('mouseup',e=>clicks.up(e,store.context),true);
   gd.addEventListener('dblclick',()=>clicks.cancel(),true);
   gd.addEventListener('mousemove',e=>{pointer=e.buttons?null:{x:e.clientX,y:e.clientY};schedule();},true);
   gd.addEventListener('mouseleave',()=>{pointer=null;schedule();});
   gd.on('plotly_relayout',schedule);gd.on('plotly_afterplot',schedule);
   let resizeFrame=0;new ResizeObserver(()=>{if(resizeFrame)cancelAnimationFrame(resizeFrame);resizeFrame=requestAnimationFrame(()=>{resizeFrame=0;if(gd.clientWidth&&gd.clientHeight)resize();});}).observe($('plotShell'));
   $('clearPins').onclick=()=>{clicks.cancel();store.clear();$('pinNotice').textContent='';renderTable();schedule();};
   $('liveCursor').onclick=()=>{store.active=null;pointer=null;renderTable();schedule();};
  }
  $('annotations').ontoggle=()=>{if($('annotations').open&&enabled)loadAnnotations();};
  $('annotationForm').onsubmit=async event=>{
   event.preventDefault();
   if(!enabled||savingAnnotation)return;
   const context=store.context,start=store.pins.find(pin=>String(pin.id)===$('annotationStart').value);
   const endId=$('annotationEnd').value,end=store.pins.find(pin=>String(pin.id)===endId);
   if(!start||start===end||endId&&!end){
    annotationStatus('Choose a start pin and, for a measurement, a different end pin.');
    return;
   }
   savingAnnotation=true;updateAnnotationForm();
   try{
    await request('save-annotation',{context,label:$('annotationLabel').value,points:end?[start,end]:[start]});
    if(context===store.context){$('annotationLabel').value='';await loadAnnotations();}
   }catch(error){if(context===store.context)annotationStatus(error.message);}
   finally{savingAnnotation=false;updateAnnotationForm();}
  };
  renderTable();
  return {
   begin(){enabled=false;updateAnnotationForm();pointer=null;clicks.cancel();hide();$('pinMarkers').replaceChildren();},
   ready(context,info={kind:'elapsed',label:''}){axisInfo=info;const count=store.pins.length;const changed=store.setContext(context);if(changed&&count)$('pinNotice').textContent='Pins cleared because the chart selection or layout changed.';enabled=true;bind();renderTable();if($('annotations').open&&listedContext!==context)loadAnnotations();schedule();},
   fail(){enabled=false;listedContext=null;annotationRevision++;$('annotationList').replaceChildren();annotationStatus('Saved items appear when the chart is ready.');store.clear();renderTable();hide();$('pinMarkers').replaceChildren();}
  };
 }
 return {Y_AXES,DOUBLE_CLICK_DELAY,PinStore,ClickTracker,axisValue,axisFraction,number,time,xLabel,annotationSummary,mount};
});
