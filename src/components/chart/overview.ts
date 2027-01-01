// The date range control: a small copy of the whole record line with a handle at each end of the selected period. Drag a
// handle to move one end, drag the period to move both, or draw a new period. The handles are sliders for the keyboard.
export interface Range {start:number;end:number}
const DAY=86400000,NS='http://www.w3.org/2000/svg',HEIGHT=46;
export class Overview {
 private first=0;private last=1;private left=0;private right=1;
 private range?:Range;
 private handles:Record<'start'|'end',HTMLElement>;
 private selected:HTMLElement;
 constructor(private host:HTMLElement,private onChange:(range?:Range)=>void){
  this.handles={start:host.querySelector<HTMLElement>('[data-handle=start]')!,end:host.querySelector<HTMLElement>('[data-handle=end]')!};
  this.selected=host.querySelector<HTMLElement>('[data-selected]')!;
  host.addEventListener('pointerdown',this.onPointerDown);
  for(const side of ['start','end'] as const)this.handles[side].addEventListener('keydown',event=>this.onKey(event,side));
 }
 // The shortest period: an hour, or 1% of all the time of the race when that is longer.
 private get shortest(){return Math.min(this.last-this.first,Math.max(3600000,(this.last-this.first)/100))}
 private get value():Range{return this.range??{start:this.first,end:this.last}}
 private timeAt(clientX:number){
  const x=clientX-this.host.getBoundingClientRect().left;
  return this.first+Math.max(0,Math.min(1,(x-this.left)/(this.right-this.left)))*(this.last-this.first);
 }
 private x(time:number){return this.left+(time-this.first)/(this.last-this.first||1)*(this.right-this.left)}
 set(range?:Range){
  if(range){
   let {start,end}=range;
   start=Math.max(this.first,Math.min(start,this.last-this.shortest));end=Math.min(this.last,Math.max(end,start+this.shortest));
   // At both ends (to the minute) the selection is the whole race.
   range=start-this.first<60000&&this.last-end<60000?undefined:{start,end};
  }
  this.range=range;this.place();this.onChange(range);
 }
 private move(side:'start'|'end',time:number){
  const {start,end}=this.value;
  this.set(side==='start'?{start:Math.min(time,end-this.shortest),end}:{start,end:Math.max(time,start+this.shortest)});
 }
 private onKey(event:KeyboardEvent,side:'start'|'end'){
  const step=({ArrowLeft:-DAY,ArrowDown:-DAY,ArrowRight:DAY,ArrowUp:DAY,PageDown:-7*DAY,PageUp:7*DAY} as Record<string,number>)[event.key];
  const time=step?this.value[side]+step:event.key==='Home'?this.first:event.key==='End'?this.last:undefined;
  if(time===undefined)return;
  event.preventDefault();this.move(side,time);
 }
 private onPointerDown=(event:PointerEvent)=>{
  if(event.button)return;
  const target=event.target as Element,side=target.closest<HTMLElement>('[data-handle]')?.dataset.handle as 'start'|'end'|undefined;
  const from=this.timeAt(event.clientX),begin=this.value;
  const pan=!side&&!!this.range&&from>=begin.start&&from<=begin.end;
  let moved=false;
  event.preventDefault();
  if(side)this.handles[side].focus({preventScroll:true,focusVisible:false} as FocusOptions);
  this.host.setPointerCapture(event.pointerId);
  // A handle is wider than its line: keep the distance between the pointer and the line.
  const offset=side?begin[side]-from:0;
  const onMove=(next:PointerEvent)=>{
   if(!moved&&Math.abs(next.clientX-event.clientX)<4)return;
   moved=true;
   const time=this.timeAt(next.clientX);
   if(side)this.move(side,time+offset);
   else if(pan){const width=begin.end-begin.start,start=Math.max(this.first,Math.min(begin.start+time-from,this.last-width));this.set({start,end:start+width})}
   else this.set({start:Math.min(from,time),end:Math.max(from,time)});
  };
  const onEnd=()=>{this.host.removeEventListener('pointermove',onMove);this.host.removeEventListener('pointerup',onEnd);this.host.removeEventListener('pointercancel',onEnd)};
  this.host.addEventListener('pointermove',onMove);this.host.addEventListener('pointerup',onEnd);this.host.addEventListener('pointercancel',onEnd);
 };
 // points: the whole record line, each y from 0 (bottom) to 1 (top). left and right are those of the big plot.
 draw(left:number,right:number,first:number,last:number,points:{time:number;y:number}[]){
  Object.assign(this,{left,right,first,last});
  const svg=this.host.querySelector('svg')!,y=(v:number)=>HEIGHT-7-v*(HEIGHT-14);
  const line=document.createElementNS(NS,'path');line.setAttribute('class','overview-line');
  line.setAttribute('d',points.map((p,i)=>`${i?'H':'M'} ${this.x(p.time)} ${i?'V ':''}${y(p.y)}`).join(' ')+(points.length?` H ${right}`:''));
  svg.replaceChildren(line);
  this.place();
 }
 private place(){
  const {start,end}=this.value,a=this.x(start),b=this.x(end);
  this.host.toggleAttribute('data-zoomed',!!this.range);
  this.selected.style.left=`${a}px`;this.selected.style.width=`${b-a}px`;
  const back=this.host.querySelectorAll<HTMLElement>('.overview-rest');
  back[0].style.left=`${this.left}px`;back[0].style.width=`${a-this.left}px`;back[1].style.left=`${b}px`;back[1].style.width=`${this.right-b}px`;
  const text=(time:number)=>new Intl.DateTimeFormat(undefined,{year:'numeric',month:'short',day:'numeric'}).format(new Date(time));
  for(const side of ['start','end'] as const){
   const handle=this.handles[side],time=side==='start'?start:end;
   handle.style.left=`${side==='start'?a:b}px`;
   handle.setAttribute('aria-valuemin',String(side==='start'?this.first:start+this.shortest));handle.setAttribute('aria-valuemax',String(side==='start'?end-this.shortest:this.last));
   handle.setAttribute('aria-valuenow',String(time));handle.setAttribute('aria-valuetext',text(time));
  }
 }
}
