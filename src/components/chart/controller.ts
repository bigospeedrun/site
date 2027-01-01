import {getEvidenceLevels,levelsToShow} from '../../lib/evidence-filters';
import { breakthroughLabelOf } from '../../lib/evidence';
import { opensEndpoint } from '../../lib/ranking';
import { chartRecords, chartWindow, chartWindowScale, chartZoomScale, chartTimeTicks, chartShowsYear, chartTickTemplate, bestUntil, scoreValue, type ChartEntry, type ChartAxis } from '../../lib/chart';
import {boundLists,RUNNING_TIME,type AxisWords,type BoundRow} from '../../lib/bound-classes';
import {ACCENT,classAxis,classSizes,tickText,type ClassAxis,type ClassTick} from '../../lib/class-axis';
import {Overview,type Range} from './overview';
import {blockPng,saveFile} from './export';
interface Payload {
 entries: ChartEntry[]; higher: boolean; limit?: number; classic?: number; integer?: boolean;
 // 'bands': integer factoring's three score bands (chart.ts bandY); limit and classic are already band y values.
 axis?: ChartAxis;
 // The list of running time classes (bound-classes.ts): the vertical axis has one band for each class.
 classes?: string;
 // With classes: the row of the classic bound, for its dashed line.
 classicRow?: BoundRow;
 // KaTeX renders at build time; the browser puts the digits of a tick label into its template (chart.ts).
 tickTemplates: Record<string,string>;
 // The name of a value on the axis: 9/4 for 2.25.
 tickNames?: Record<string,string>;
 levels: Record<string,string>;
}
const NS='http://www.w3.org/2000/svg';
// The width of the downloaded image in CSS pixels: the width of the plot on a desktop page.
const PICTURE_WIDTH=1176;
// Avatar geometry: photo radius, a level ring outside it, and a surface halo between neighbors.
const RING=3,halo=(r:number)=>r+RING+1.5;
function svg<K extends keyof SVGElementTagNameMap>(tag:K,attrs:Record<string,string|number>={}) {
 const el=document.createElementNS(NS,tag);
 for(const [key,value] of Object.entries(attrs))el.setAttribute(key,String(value));
 return el;
}
class ProgressChart extends HTMLElement {
 private data!:Payload;
 private observer?:ResizeObserver;
 // Undefined shows all dates.
 private range?:Range;
 private overview?:Overview;
 private frame=0;
 private showYear=false;
 private pinnedId?:string;
 private hoverId?:string;
 // Visible marks of the last draw, in time order, for pointer hit tests and arrow keys.
 private marks:{entry:ChartEntry;x:number;y:number;point:SVGGElement}[]=[];
 private hitRadius=0;
 private onDocumentClick=(event:MouseEvent)=>{
  const target=event.target;
  if(!(target instanceof Element))return;
  if(this.contains(target)&&target.closest('.plot-point, .plot-tooltip'))return;
  this.unpin();
 };
 private onDocumentKeydown=(event:KeyboardEvent)=>{if(event.key==='Escape')this.unpin()};
 private onPointerLeave=()=>{this.setHover(undefined);if(!this.pinnedId)this.closeTooltip()};
 private levels:string[]=[];
 // The record line of the selected levels (chartRecords), kept while the period changes.
 // all: the same with the results that the bands have no place for, for the line "Best bound".
 private line:{levels?:string;records:ChartEntry[];all:ChartEntry[]}={records:[],all:[]};
 private onEvidenceChange=(event:Event)=>{
  const levels=(event as CustomEvent<{levels:string[]}>).detail?.levels;
  if(!Array.isArray(levels))return;
  this.levels=levels.filter(level=>Object.hasOwn(this.data.levels,level));
  this.draw();
 };
 connectedCallback(){
  this.data=JSON.parse(this.dataset.chart!);
  // Without the checkbox "Show claimed results" the page shows all its results.
  const toggle=this.querySelector('claimed-toggle')!==null;
  this.levels=toggle?getEvidenceLevels():levelsToShow(true);
  if(toggle)window.addEventListener('evidence-filter-change',this.onEvidenceChange);
  // Once: an element that comes back to the page keeps the listeners of its own parts.
  if(!this.overview)this.setupTools();
  document.addEventListener('click',this.onDocumentClick);
  document.addEventListener('keydown',this.onDocumentKeydown);
  this.addEventListener('pointerleave',this.onPointerLeave);
  this.observer=new ResizeObserver(()=>this.draw());
  this.observer.observe(this);
  this.draw();
  void document.fonts.ready.then(()=>{if(this.isConnected)this.draw()});
 }
 disconnectedCallback(){
  this.observer?.disconnect();
  window.removeEventListener('evidence-filter-change',this.onEvidenceChange);
  document.removeEventListener('click',this.onDocumentClick);
  document.removeEventListener('keydown',this.onDocumentKeydown);
  this.removeEventListener('pointerleave',this.onPointerLeave);
 }
 private unpin(){
  this.pinnedId=undefined;
  this.querySelectorAll('.plot-point').forEach(point=>point.setAttribute('aria-pressed','false'));
  this.closeTooltip();
 }
 private closeTooltip(){this.querySelector<HTMLElement>('.plot-tooltip')!.hidden=true}
 private setupTools(){
  const plot=this.querySelector<SVGSVGElement>('svg.progress-svg')!;
  // One pointer handler for the whole plot: the record nearest to the pointer wins,
  // so a record partly under newer avatars is reachable on its visible part.
  plot.addEventListener('pointermove',event=>{
   const mark=this.markAt(event);
   this.setHover(mark?.entry.id);
   if(mark&&!this.pinnedId)this.showMark(mark);
   else if(!mark&&!this.pinnedId)this.closeTooltip();
  });
  plot.addEventListener('click',event=>{const mark=this.markAt(event);if(mark)this.toggle(mark)});
  const all=this.querySelector<HTMLButtonElement>('[data-range-all]')!;
  this.overview=new Overview(this.querySelector<HTMLElement>('[data-overview]')!,range=>{
   this.range=range;all.hidden=!range;
   // A drag gives many moves; draw at most once for each frame.
   cancelAnimationFrame(this.frame);this.frame=requestAnimationFrame(()=>this.draw());
  });
  all.addEventListener('click',()=>{this.overview!.set(undefined);this.querySelector<HTMLElement>('[data-handle=start]')!.focus({preventScroll:true})});
  const download=this.querySelector<HTMLButtonElement>('[data-download]')!,error=this.querySelector<HTMLElement>('[data-download-error]')!;
  download.addEventListener('click',async()=>{
   download.disabled=true;error.hidden=true;
   try{
    // The day as the plot shows it, in the form 2026-12-31.
    const date=new Intl.DateTimeFormat('en-CA',{year:'numeric',month:'2-digit',day:'2-digit',...(this.dateOnly?{timeZone:'UTC'}:{})}).format(this.range?.end??Math.max(...this.data.entries.map(e=>e.time)));
    saveFile(await this.picture(),`${this.dataset.file}-${date}.png`);
   }catch(reason){console.error(reason);error.hidden=false}
   finally{download.disabled=false}
  });
 }
 // The image has one shape on every screen. A copy of the element draws itself at that width, and it leaves the page before
 // the browser paints it.
 private picture():Promise<Blob>{
  const copy=this.cloneNode(true) as ProgressChart;
  copy.querySelector('info-tooltip')?.remove();
  copy.dataset.picture='';copy.range=this.range;
  copy.style.cssText=`position:fixed;left:0;top:0;width:${PICTURE_WIDTH}px;margin:0`;
  this.after(copy);
  try{return blockPng(copy.querySelector<HTMLElement>('[data-plot-card]')!)}
  finally{copy.remove()}
 }
 // Every entry has a day without a time: days are then UTC days.
 private get dateOnly(){return this.data.entries.every(e=>/^\d{4}-\d{2}-\d{2}$/.test(e.date))}
 private tickLabel(tex:string){
  const {template,digits}=chartTickTemplate(tex),html=this.data.tickTemplates[template];
  return html===undefined?tex:digits===undefined?html:html.replaceAll('88888',this.data.tickNames?.[digits]??digits);
 }
 // The best result of the period at the selected levels: the last record, or the one in force when the period has none.
 // `on` names the day, and the time when needed, when a later result is better (chart.ts bestUntil).
 private drawLeader(entry:ChartEntry|undefined,on:string|undefined){
  const line=this.querySelector<HTMLElement>('[data-leader]')!;
  line.hidden=!entry;line.replaceChildren();
  if(!entry)return;
  const bound=document.createElement('span');bound.innerHTML=entry.short?entry.boundHtml.replaceAll(...entry.short):entry.boundHtml;
  const name=document.createElement('span');name.className='leader-name';
  if(entry.avatar){const image=document.createElement('img');image.src=entry.avatar;image.alt='';image.width=image.height=22;name.append(image)}
  else{const text=document.createElement('span');text.className='leader-initials';text.textContent=entry.initials??'?';text.setAttribute('aria-hidden','true');name.append(text)}
  name.append(entry.author);
  const label=document.createElement('span');label.textContent=on?`Best bound on ${on}:`:'Best bound:';
  line.append(label,bound,name);
  const level=document.createElement('span');level.className=`leader-level ${entry.level}`;level.textContent=this.data.levels[entry.level];line.append(level);
 }
 private markAt(event:MouseEvent){
  const box=this.querySelector<SVGSVGElement>('svg.progress-svg')!.getBoundingClientRect();
  const px=event.clientX-box.left,py=event.clientY-box.top;
  let best:(typeof this.marks)[number]|undefined,distance=this.hitRadius;
  for(const mark of this.marks){const d=Math.hypot(mark.x-px,mark.y-py);if(d<=distance){best=mark;distance=d}}
  return best;
 }
 private setHover(id?:string){
  if(this.hoverId===id)return;
  this.hoverId=id;
  for(const mark of this.marks)mark.point.toggleAttribute('data-hover',mark.entry.id===id);
 }
 private toggle(mark:(typeof this.marks)[number]){
  if(this.pinnedId===mark.entry.id){this.unpin();return}
  this.pinnedId=mark.entry.id;
  this.marks.forEach(other=>other.point.setAttribute('aria-pressed',String(other===mark)));
  this.showMark(mark);
 }
 private showMark(mark:(typeof this.marks)[number]){
  const plot=this.querySelector<SVGSVGElement>('svg.progress-svg')!;
  this.showEntry(mark.entry,mark.x,mark.y,plot.clientWidth||plot.getBoundingClientRect().width,plot.getBoundingClientRect().height);
 }
 private draw(){
  const {entries,higher,limit,classic,integer,axis,classicRow}=this.data,list=this.data.classes===undefined?undefined:boundLists[this.data.classes];
  const levels=new Set(this.levels);
  const key=this.levels.join();
  if(this.line.levels!==key){
   const placed=entries.filter(e=>!e.noPlace),records=chartRecords(placed,levels,higher);
   this.line={levels:key,records,all:placed.length===entries.length?records:chartRecords(entries,levels,higher)};
  }
  const whole=chartWindow(entries,levels,higher,0,this.line.records),view=this.range?chartWindow(entries,levels,higher,this.range,this.line.records):whole;
  const {start,end,carry,records}=view;
  const wholeScale=chartWindowScale(whole,limit,false,classic,integer,axis);
  const scale=this.range?chartZoomScale(view,integer,axis):wholeScale;
  this.querySelectorAll('[data-scale-name]').forEach(label=>label.textContent=scale.log?'log':'linear');
  const plot=this.querySelector<SVGSVGElement>('svg.progress-svg')!;
  const labels=this.querySelector<HTMLElement>('.plot-labels')!;
  const state=this.querySelector<HTMLElement>('.plot-state')!;
  const reference=this.querySelector<HTMLElement>('.plot-reference')!;
  plot.replaceChildren();labels.replaceChildren();this.closeTooltip();
  const area=this.querySelector<HTMLElement>('.plot-area')!,width=area.clientWidth;
  if(!width)return;
  const dateOnlyAxis=this.dateOnly;
  const day=(time:number)=>new Intl.DateTimeFormat(undefined,{year:'numeric',month:'short',day:'numeric',...(dateOnlyAxis?{timeZone:'UTC'}:{})}).format(new Date(time));
  const shown=new Set(records.map(e=>e.level));
  const best=this.line.all.filter(e=>e.time<=end).at(-1),until=bestUntil(best,this.line.all,end,day);
  const noPlace=this.querySelector<HTMLElement>('[data-no-place]'),missing=entries.filter(e=>e.noPlace&&levels.has(e.level)).length;
  if(noPlace){noPlace.hidden=!missing;noPlace.textContent=missing===1?'1 result is not in the plot.':`${missing} results are not in the plot.`}
  this.drawLeader(best,until&&day(end)+(until==='time'?', '+new Intl.DateTimeFormat(undefined,{hour:'numeric',minute:'2-digit'}).format(new Date(end)):''));
  const showYear=chartShowsYear(start,end);this.showYear=showYear;
  const mobile=width<600,height=list?area.clientHeight:mobile?380:330,right=width-(mobile?list?0:12:20),top=list?10:26;
  const tickStep=mobile?Math.max(1,Math.ceil((scale.ticks.length-1)/3)):1;
  const yTicks=list?[]:scale.ticks.filter((_,i)=>i%tickStep===0||i===scale.ticks.length-1);
  const tickLabels=yTicks.map(tick=>{
   const label=document.createElement('span');label.className='axis-tick';label.innerHTML=this.tickLabel(tick.tex);labels.append(label);
   return label;
  });
  // The height of the date labels does not depend on the width of the tick labels, so the bands come first.
  const showTimes=chartTimeTicks(start,end,3).showTimes&&entries.some(e=>e.time>=start&&!/^\d{4}-\d{2}-\d{2}$/.test(e.date));
  const bottom=height-(showTimes?57:40)-(mobile&&showYear?17:0),radius=mobile?10:11,inset=halo(radius);
  const sizes=classSizes(mobile,height,height-bottom);
  // A selected period has the dashed line of the classic bound only when it is the whole race.
  const regions=list&&entries.length?classAxis(list,[...(carry?[carry]:[]),...records,...(classicRow&&!this.range?[classicRow]:[])],sizes):undefined;
  const classLabel=(name:string,tex:string,top:number,tick?:ClassTick)=>{
   const label=document.createElement('span'),html=(this.data.tickTemplates[tex]??'').replaceAll(ACCENT,'var(--accent)');
   label.className=name;label.innerHTML=tick?tickText(html,tick):html;label.style.top=`${top}px`;labels.append(label);return label;
  };
  // A wide plot has the formulas in a column before the values. A narrow one has each formula at the top of its band.
  const formulas=regions?.regions.map(region=>{
   const label=classLabel(mobile?'class-formula above':'class-formula',region.formula,mobile?region.top+1:(region.top+region.bottom)/2);
   if(region.scale){const name=document.createElement('span');name.className='class-scale';name.textContent=`${region.scale} scale`;label.append(name)}
   // A formula that is wider than a narrow phone gets smaller.
   const room=width-8,wide=label.getBoundingClientRect().width;
   if(mobile&&wide>room)label.style.fontSize=`${Math.floor(100*room/wide)}%`;
   return label;
  })??[];
  // The columns of each band: its formula, then its values. The widest band sets the left end of the plot.
  const columns=Math.max(0,...(regions?.regions.map((region,i)=>{
   const values=region.ticks.map(tick=>classLabel('class-tick',tick.template,tick.y,tick));tickLabels.push(...values);
   const widest=Math.max(0,...values.map(label=>label.getBoundingClientRect().width));
   return mobile?widest:formulas[i].getBoundingClientRect().width+(widest?18+widest:0);
  })??[]));
  // Reserve space for the rendered KaTeX labels, their padding, and the rotated title.
  const axisTitle=this.querySelector<HTMLElement>('.plot-axis-title')!;
  const titleRight=axisTitle.getClientRects().length?axisTitle.getBoundingClientRect().right-plot.getBoundingClientRect().left:0;
  const widestTick=Math.max(0,...tickLabels.map(label=>label.getBoundingClientRect().width));
  // The bands also hold their labels. The words of the axis stand before them.
  const side=mobile?0:28,space=mobile?4:8;
  const left=Math.ceil(regions?side+space+columns+space:Math.max(mobile?60:108,widestTick+(titleRight?titleRight+12:4)));
  const ticks=chartTimeTicks(start,end,mobile?3:Math.min(6,Math.max(3,Math.floor((right-left)/155))));
  // On narrow plots, reserve both endpoints before trying a middle label.
  const middle=ticks.times.filter(t=>t>start&&t<end).sort((a,b)=>Math.abs(a-(start+end)/2)-Math.abs(b-(start+end)/2))[0];
  const times=mobile?[...new Set([start,end,...(middle===undefined?[]:[middle])])]:dateOnlyAxis&&end-start<=86400000?[...new Set([start,end])]:ticks.times;
  plot.setAttribute('viewBox',`0 0 ${width} ${height}`);
  const transform=(v:number)=>scale.log?Math.log10(v):v;
  // Values map inside an inset of one avatar halo, so no avatar crosses the axes,
  // their labels, or the top of the plot.
  const y=(v:number)=>bottom-inset-(transform(v)-scale.lo)/(scale.hi-scale.lo)*(bottom-top-2*inset);
  const x=(time:number)=>start===end?(left+right)/2:left+inset+(time-start)/(end-start)*(right-left-2*inset);
  const place=(e:ChartEntry)=>regions?regions.y(e):y(scoreValue(e.score,axis));
  if(regions){
   for(const label of tickLabels)label.style.left=`${left-space}px`;
   for(const label of formulas)label.style.left=`${side+space}px`;
   this.drawBands(plot,regions,side,left,right,list?.words??RUNNING_TIME);
  }
  let previousTickBottom=-Infinity;
  for(let index=yTicks.length-1;index>=0;index--){
   const py=y(yTicks[index].value),label=tickLabels[index];
   const halfHeight=label.getBoundingClientRect().height/2;
   // A final log-scale tick can be much closer than the regular tick step.
   if(py-halfHeight<previousTickBottom+8){label.remove();continue}
   previousTickBottom=py+halfHeight;
   plot.append(svg('line',{x1:left,x2:right,y1:py,y2:py,class:'plot-grid'}));
   label.style.left=`${left}px`;label.style.top=`${py}px`;
  }
  // An Other bounds page without a classic bound has no limit and no dashed line.
  // A selected period has the dashed line only when its own results reach it.
  const line=classic??limit,dashed=list?classicRow!==undefined&&!this.range:line!==undefined&&(!this.range||(transform(line)>=scale.lo&&transform(line)<=scale.hi));
  const lineY=()=>regions?regions.y(classicRow!):y(line!);
  reference.hidden=!dashed;
  if(dashed){
   const limitY=lineY();
   plot.append(svg('line',{x1:left,x2:right,y1:limitY,y2:limitY,class:'plot-limit'}));
  }
  if(entries.length){
   const count=times.length;
   const occupied: {left:number;right:number}[]=[];
   for(let i=0;i<count;i++){
    const time=times[i],px=x(time);
    plot.append(svg('line',{x1:px,x2:px,y1:top,y2:bottom,class:'plot-grid'}));
    const labelX=Math.max(30,Math.min(width-30,px));
    const tick=svg('text',{x:labelX,y:bottom+18,'text-anchor':'middle',class:'plot-date'});
    const d=new Date(time);
    const dateOnly=dateOnlyAxis||entries.some(e=>e.time===time&&/^\d{4}-\d{2}-\d{2}$/.test(e.date));
    tick.textContent=new Intl.DateTimeFormat(undefined,{...(showYear&&!mobile?{year:'numeric' as const}:{}),month:'short',day:'numeric',...(dateOnly?{timeZone:'UTC'}:{})}).format(d);plot.append(tick);
    const tickLabels=[tick];
    if(mobile&&showYear){const year=svg('text',{x:labelX,y:bottom+35,'text-anchor':'middle',class:'plot-date'});year.textContent=new Intl.DateTimeFormat(undefined,{year:'numeric',...(dateOnly?{timeZone:'UTC'}:{})}).format(d);plot.append(year);tickLabels.push(year)}
    if(showTimes&&!dateOnly){const t=svg('text',{x:labelX,y:bottom+(mobile&&showYear?52:35),'text-anchor':tick.getAttribute('text-anchor')!,class:'plot-date'});t.textContent=new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(d);plot.append(t);tickLabels.push(t)}
    // Measure the rendered text, including localized month names and time rows.
    const halfWidth=Math.max(...tickLabels.map(label=>label.getBBox().width))/2;
    const center=Math.max(halfWidth+4,Math.min(width-halfWidth-4,labelX));
    if(occupied.some(box=>center-halfWidth<box.right+10&&center+halfWidth>box.left-10)){
     tickLabels.forEach(label=>label.remove());
    }else{
     tickLabels.forEach(label=>label.setAttribute('x',String(center)));
     occupied.push({left:center-halfWidth,right:center+halfWidth});
    }
   }
   const axis=svg('text',{x:(left+right)/2,y:height-3,'text-anchor':'middle',class:'plot-date'});
   axis.textContent=dateOnlyAxis?'Date':'Date (local time)';plot.append(axis);
  }
  if(records.length||carry){
   const path=(carry?`M ${left} ${place(carry)} `:'')+records.map((e,i)=>`${i||carry?'H':'M'} ${x(e.time)} ${i||carry?'V':''} ${place(e)}`).join(' ')+` H ${right}`;
   const clipId=`chart-clip-${crypto.randomUUID()}`;
   const clip=svg('clipPath',{id:clipId});
   for(const part of regions?.regions??[{top,bottom}])clip.append(svg('rect',{x:left,y:part.top,width:right-left,height:part.bottom-part.top}));plot.append(clip);
   if(regions){
    const between=svg('clipPath',{id:`${clipId}-gaps`});
    regions.regions.forEach((part,i,all)=>{if(i)between.append(svg('rect',{x:left,y:all[i-1].bottom,width:right-left,height:part.top-all[i-1].bottom}))});
    plot.append(between,svg('path',{d:path,class:'class-gap','clip-path':`url(#${clipId}-gaps)`}));
   }
   plot.append(svg('path',{d:path,class:'plot-record','clip-path':`url(#${clipId})`}));
  }
  // The marks of the evidence levels that the plot shows.
  this.querySelectorAll<HTMLElement>('.plot-levels [data-level]').forEach(mark=>mark.hidden=!shown.has(mark.dataset.level!));
  this.querySelector<HTMLElement>('[data-range-text]')!.textContent=day(start)===day(end)?day(start):`${day(start)} to ${day(end)}`;
  const wholeRegions=list&&whole.records.length?classAxis(list,whole.records,sizes):undefined;
  const height01=(e:ChartEntry)=>wholeRegions?1-(wholeRegions.y(e)-top)/(bottom-top):(transformWhole(scoreValue(e.score,axis))-wholeScale.lo)/(wholeScale.hi-wholeScale.lo);
  const transformWhole=(v:number)=>wholeScale.log?Math.log10(v):v;
  this.overview!.draw(left+inset,right-inset,whole.start,whole.end,whole.records.map(e=>({time:e.time,y:height01(e)})));
  // Every record is an avatar at its true position, drawn in date order: newer on top.
  this.hitRadius=radius+RING;
  const avatarClip=`avatar-clip-${crypto.randomUUID()}`;
  const clip=svg('clipPath',{id:avatarClip,clipPathUnits:'objectBoundingBox'});clip.append(svg('circle',{cx:.5,cy:.5,r:.5}));plot.append(clip);
  this.marks=[];
  records.forEach((entry,index)=>{
   const px=x(entry.time),py=place(entry);
   const point=svg('g',{transform:`translate(${px},${py})`,class:`plot-point ${entry.level}`,tabindex:0,role:'button','aria-pressed':String(this.pinnedId===entry.id),'aria-label':`Player: ${entry.author}, ${this.entryLevel(entry)}. Show bound and source.`, 'data-entry-id':entry.id});
   this.drawAvatar(point,entry,radius,avatarClip);
   const mark={entry,x:px,y:py,point};
   this.marks.push(mark);
   point.addEventListener('focus',()=>{if(!this.pinnedId)this.showMark(mark)});
   point.addEventListener('keydown',event=>{
    if(event.key==='Enter'||event.key===' '){event.preventDefault();if(!event.repeat)this.toggle(mark)}
    // Arrow keys reach every record, including one that newer avatars cover.
    if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();this.marks[index+(event.key==='ArrowLeft'?-1:1)]?.point.focus()}
   });
   plot.append(point);
   if(this.pinnedId===entry.id)this.showMark(mark);
  });
  // The words of the dashed line go above or below it where no mark is: as near as possible to the right end for a classic
  // bound (the record line moves away from it), to the left end for a limit. Without a free place they go under the plot.
  const note=this.querySelector<HTMLElement>('[data-reference-note]')!;note.hidden=true;
  if(dashed){
   // In a band that is one line, the words stand on the line, and the formula of the band is their formula.
   const limitY=lineY(),own=regions?.regions.some(region=>region.line===limitY);
   this.querySelectorAll<HTMLElement>('[data-classic-formula]').forEach(part=>part.hidden=!!own);
   const w=reference.offsetWidth,h=reference.offsetHeight,space=radius+RING;
   const free=(px:number,py:number)=>!this.marks.some(m=>m.x>px-space&&m.x<px+w+space&&m.y>py-space&&m.y<py+h+space);
   const count=Math.max(0,Math.floor((right-w-left)/8));
   const columns=Array.from({length:count+1},(_,i)=>classic!==undefined||classicRow?right-w-i*8:left+i*8);
   const place=columns.flatMap(px=>(own?[limitY-h/2]:[limitY-h-2,limitY+3].filter(py=>py>=(regions?top+(sizes.head?.scale??0):0)&&py+h<=bottom)).filter(()=>!regions||px>=left).map(py=>({px,py}))).find(({px,py})=>free(px,py));
   if(place){reference.style.left=`${place.px}px`;reference.style.top=`${place.py}px`}
   else{reference.hidden=true;note.hidden=false}
  }
  this.hoverId=undefined;
  if(this.pinnedId&&!records.some(entry=>entry.id===this.pinnedId))this.unpin();
  state.textContent=!entries.length?'No publication dates are known for these entries. See the table for their bounds.':!records.length&&!carry?'No dated Lean Verified result in this period.':'';
 }
 // The band of each class, its grid lines, and, where there is space before the bands, the direction of the axis.
 private drawBands(plot:SVGSVGElement,axis:ClassAxis,side:number,left:number,right:number,words:AxisWords){
  for(const region of axis.regions){
   plot.append(svg('rect',{x:side,y:region.top,width:right-side,height:region.bottom-region.top,class:'class-band'}));
   for(const y of region.line===undefined?region.ticks.map(tick=>tick.y):[region.line])plot.append(svg('line',{x1:left,x2:right,y1:y,y2:y,class:'plot-grid'}));
  }
  if(!side)return;
  const top=axis.regions[0].top,bottom=axis.regions.at(-1)!.bottom;
  for(const [text,y,anchor] of [[`${words.worse} →`,top,'end'],[words.axis,(top+bottom)/2,'middle'],[`← ${words.better}`,bottom,'start']] as const){
   const word=svg('text',{transform:`translate(16,${y}) rotate(-90)`,'text-anchor':anchor,class:'plot-date'});word.textContent=text;plot.append(word);
  }
 }
 // The ring color encodes the evidence level; its lightness differs per level too.
 // A halo in the surface color keeps overlapping avatars apart.
 private drawAvatar(point:SVGGElement,entry:ChartEntry,r:number,clipId:string){
  point.append(svg('circle',{r:halo(r)+2.5,class:'avatar-focus'}),svg('circle',{r:halo(r),class:'avatar-ring'}));
  point.append(svg('circle',{r,class:'avatar-initials'}));
  if(entry.avatar)point.append(svg('image',{href:entry.avatar,x:-r,y:-r,width:2*r,height:2*r,preserveAspectRatio:'xMidYMid slice','clip-path':`url(#${clipId})`}));
  else{
   const text=svg('text',{class:'avatar-text','text-anchor':'middle','dominant-baseline':'central','font-size':9});text.textContent=entry.initials??'?';
   point.append(text);
  }
  point.append(svg('circle',{r:r+RING/2,class:`avatar-outline ${entry.level}`}));
 }
 private entryLevel(entry:ChartEntry){return entry.isBreakthrough?breakthroughLabelOf(entry.assisted)+(entry.level==='lean-verified'?' · Lean Verified':''):this.data.levels[entry.level]}
 private showEntry(entry:ChartEntry,x:number,y:number,width:number,height:number){
  const tooltip=this.querySelector<HTMLElement>('.plot-tooltip')!;
  tooltip.replaceChildren();tooltip.hidden=false;
  const author=document.createElement('strong');author.textContent=`Player: ${entry.author}`;
  const bound=document.createElement('p');bound.className='plot-bound';bound.innerHTML=entry.boundHtml;
  const dateOnly=/^\d{4}-\d{2}-\d{2}$/.test(entry.date);
  const date=document.createElement('p');date.textContent=new Intl.DateTimeFormat(undefined,{...(this.showYear?{year:'numeric'} as const:{}),month:'short',day:'numeric',...(dateOnly?{timeZone:'UTC'}:{hour:'numeric',minute:'2-digit'} as const)}).format(new Date(entry.time));
  const level=document.createElement('p');level.textContent=this.entryLevel(entry);
  const link=document.createElement('a');link.href=entry.url;link.textContent='Read the source';
  if(new URL(entry.url,location.href).hostname==='github.com'){link.target='_blank';link.rel='noopener'}
  tooltip.append(author,bound,date,level);
  // A DFT rate row is an open 1/2 too, but its bound states the rate (Nil, Ask 97536155): no endpoint note.
  if(opensEndpoint(entry)){const note=document.createElement('p');note.textContent='This endpoint is not attained.';tooltip.append(note)}
  tooltip.append(link);
  const tooltipWidth=tooltip.offsetWidth,tooltipHeight=tooltip.offsetHeight;
  const left=x+16+tooltipWidth<=width-4?x+16:x-16-tooltipWidth;
  const top=y+16+tooltipHeight<=height-4?y+16:y-16-tooltipHeight;
  tooltip.style.left=`${Math.max(4,Math.min(left,width-tooltipWidth-4))}px`;
  tooltip.style.top=`${Math.max(4,Math.min(top,height-tooltipHeight-4))}px`;
 }
}
if(!customElements.get('progress-chart'))customElements.define('progress-chart',ProgressChart);
