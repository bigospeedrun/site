// The plot block as a PNG, made in the browser with no dependency: a copy of the block goes into an SVG <foreignObject>
// with the page's own CSS, its fonts and its avatars as data URLs, and a canvas draws it. The browser lays out the copy
// with its own text engine, so the picture has the fonts, the KaTeX and the theme of the page.
const SVG='http://www.w3.org/2000/svg',XHTML='http://www.w3.org/1999/xhtml';
const dataUrls=new Map<string,Promise<string>>();
function dataUrl(url:string):Promise<string>{
 if(url.startsWith('data:'))return Promise.resolve(url);
 let result=dataUrls.get(url);
 if(!result){
  result=(async()=>{
   const response=await fetch(url);
   if(!response.ok)throw new Error(`${response.status} ${url}`);
   const blob=await response.blob();
   return await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(reader.error);reader.readAsDataURL(blob)});
  })();
  result.catch(()=>dataUrls.delete(url));
  dataUrls.set(url,result);
 }
 return result;
}
const fontKey=(family:string,weight:string,style:string)=>[family.replace(/["']/g,''),weight==='normal'?'400':weight==='bold'?'700':weight,style].join('|');
// The rules that apply now: a media query gives its rules only when it matches the window, because the picture is its own
// small document. Of the font files, only those that the page has loaded.
async function pageCss():Promise<string>{
 const loaded=new Set([...document.fonts].filter(face=>face.status==='loaded').map(face=>fontKey(face.family,face.weight,face.style)));
 const parts:(string|Promise<string>)[]=[];
 const read=(rules:CSSRuleList,base:string)=>{
  for(const rule of rules){
   if(rule instanceof CSSStyleRule)parts.push(rule.cssText);
   else if(rule instanceof CSSMediaRule){if(matchMedia(rule.conditionText).matches)read(rule.cssRules,base)}
   else if(rule instanceof CSSFontFaceRule){
    const family=rule.style.getPropertyValue('font-family'),weight=rule.style.getPropertyValue('font-weight')||'400',style=rule.style.getPropertyValue('font-style')||'normal';
    const file=/url\(["']?([^"')]+\.woff2)["']?\)/.exec(rule.style.getPropertyValue('src'))?.[1];
    if(file&&loaded.has(fontKey(family,weight,style)))parts.push(dataUrl(new URL(file,base).href).then(data=>`@font-face{font-family:${family};font-weight:${weight};font-style:${style};src:url("${data}") format("woff2")}`));
   }
  }
 };
 for(const sheet of document.styleSheets){
  // A browser extension can add a sheet of another origin, whose rules the page cannot read. It is not ours.
  let rules:CSSRuleList;try{rules=sheet.cssRules}catch{continue}
  read(rules,sheet.href??location.href);
 }
 return (await Promise.all(parts)).join('\n');
}
export async function blockPng(block:HTMLElement,scale=2):Promise<Blob>{
 // Everything that reads the block comes before the first await: the caller then removes the block from the page.
 const {width,height}=block.getBoundingClientRect(),background=getComputedStyle(block).backgroundColor;
 const copy=block.cloneNode(true) as HTMLElement;
 copy.querySelectorAll('[data-not-in-image]').forEach(node=>node.remove());
 // The host element again, empty but for the block, so that its CSS selectors match.
 const host=block.closest('progress-chart')!.cloneNode(false) as HTMLElement;
 host.removeAttribute('data-chart');host.style.cssText='margin:0';host.append(copy);
 copy.dataset.image='';
 copy.style.cssText+=`;width:${width}px;height:${height}px;margin:0`;
 await Promise.all([...copy.querySelectorAll('image, img')].map(async image=>{
  const name=image.localName==='img'?'src':'href',url=image.getAttribute(name);
  if(url)image.setAttribute(name,await dataUrl(new URL(url,location.href).href));
  // WebKit decodes an image later than the picture, unless it must do so at once.
  image.setAttribute('decoding','sync');
 }));
 const body=document.createElementNS(XHTML,'body');body.append(host);
 const style=document.createElementNS(SVG,'style');style.textContent=await pageCss();
 const frame=document.createElementNS(SVG,'foreignObject');
 frame.setAttribute('width',String(width));frame.setAttribute('height',String(height));frame.append(body);
 // The canvas makes the scale: WebKit does not scale a <foreignObject> by the viewBox.
 const picture=document.createElementNS(SVG,'svg');
 const root=document.documentElement;
 for(const [name,value] of [['viewBox',`0 0 ${width} ${height}`],['width',width],['height',height],['lang',root.lang||'en'],
  ['data-theme',root.dataset.theme??(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')],['style',`font-size:${getComputedStyle(root).fontSize}`]])picture.setAttribute(String(name),String(value));
 picture.append(style,frame);
 const image=new Image();
 image.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(picture));
 await image.decode();
 const canvas=document.createElement('canvas');
 canvas.width=Math.round(width*scale);canvas.height=Math.round(height*scale);
 const context=canvas.getContext('2d')!;
 // The height of the block is not a whole number of pixels: its color fills the last row.
 context.fillStyle=background;context.fillRect(0,0,canvas.width,canvas.height);
 context.scale(scale,scale);context.drawImage(image,0,0,width,height);
 return await new Promise<Blob>((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(new Error('The browser gave no image.')),'image/png'));
}
export function saveFile(blob:Blob,name:string):void{
 const url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;link.download=name;document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),10000);
}
