// A record post cannot name an author or the AI assistance correctly before somebody has read the submission (Lead, 2027-01-01, task
// 899750d3): 13 of 61 posts of December 2026 went out before the credit note, and an X post cannot be edited. So the post of a direct
// submission waits until data/direct-notes.json has its note, with the field `assistance`. The row itself never waits.
export type DirectNotes=Record<string,{assistance?:string}>;
export const NO_ASSISTANCE='none stated';
// The newest submission when the rule began: for it and the older ones, any note counts.
const LAST_WITHOUT_FIELD=498;
// The Discord post waits this long at most, because we can edit it. The X post waits for the note without a limit.
export const CREDIT_LIMIT=6*60*60*1000;
// The line "AI assistance: ..." in the posts. OFF until Nil approves the text.
export const SHOW_ASSISTANCE:boolean=false;

// Feed ids: "direct-issue-479" on a Big O board, "direct-issue-479:1/2938" on an Other bounds board. Another row (a claim by hand) has
// its note in the same commit, so it never waits.
const direct=(id:string)=>id.match(/^(direct-(?:issue|pr)-(\d+))(?::|$)/);
export function creditConfirmed(id:string,notes:DirectNotes):boolean {
 const match=direct(id);
 if(!match)return true;
 const note=Object.hasOwn(notes,match[1])?notes[match[1]]:undefined;
 return note!==undefined&&(note.assistance!==undefined||Number(match[2])<=LAST_WITHOUT_FIELD);
}
// The tools that helped, or undefined when the note names none.
export function assistanceOf(id:string,notes:DirectNotes):string|undefined {
 const key=direct(id)?.[1],text=key!==undefined&&Object.hasOwn(notes,key)?notes[key].assistance:undefined;
 return text===undefined||text===NO_ASSISTANCE?undefined:text;
}
