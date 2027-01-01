import {evidenceLevels, type EvidenceLevel} from './evidence.ts';
// "Show claimed results": one setting for all the tables and plots of the visit, on by default (Nil, 2026-12-31). It replaced a
// list of levels under the key bigospeedrun-evidence-levels; an old list in a browser is not read.
export const claimedStorageKey='bigospeedrun-show-claimed';
export const parseShowsClaimed=(value:string|null):boolean=>value!=='false';
let shown:boolean|undefined;
export function showsClaimed():boolean{
 if(shown===undefined){try{shown=parseShowsClaimed(sessionStorage.getItem(claimedStorageKey))}catch{shown=true}}
 return shown;
}
export const levelsToShow=(claimed:boolean):EvidenceLevel[]=>evidenceLevels.map(level=>level.id).filter(id=>claimed||id==='lean-verified');
export const getEvidenceLevels=():EvidenceLevel[]=>levelsToShow(showsClaimed());
const announce=()=>window.dispatchEvent(new CustomEvent('evidence-filter-change',{detail:{levels:getEvidenceLevels()}}));
export function setShowsClaimed(value:boolean):void{
 shown=value;
 try{sessionStorage.setItem(claimedStorageKey,String(value))}catch{/* The checkbox still works when storage is unavailable. */}
 announce();
}
export function subscribeEvidenceLevels(callback:()=>void):()=>void{
 window.addEventListener('evidence-filter-change',callback);
 return ()=>window.removeEventListener('evidence-filter-change',callback);
}
// History navigation can restore checkbox values after custom elements initialize.
// Reapply stored state after the browser restores the document's form controls.
if(typeof window!=='undefined')window.addEventListener('pageshow',()=>{
 requestAnimationFrame(()=>{shown=undefined;announce()});
});
