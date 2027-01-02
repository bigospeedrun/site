// A record post cannot name an author correctly before somebody has read the submission (Lead, 2027-01-01, task
// 899750d3): 13 of 61 posts of December 2026 went out before the credit note, and an X post cannot be edited. So the post of a direct
// submission waits until data/direct-notes.json has its note. The row itself never waits.
export type DirectNotes=Record<string,unknown>;
// The Discord post waits this long at most, because we can edit it. The X post waits for the note without a limit.
export const CREDIT_LIMIT=6*60*60*1000;

// Feed ids: "direct-issue-479" on a Big O board, "direct-issue-479:1/2938" on an Other bounds board. Another row (a claim by hand) has
// its note in the same commit, so it never waits.
const direct=(id:string)=>id.match(/^(direct-(?:issue|pr)-\d+)(?::|$)/);
export function creditConfirmed(id:string,notes:DirectNotes):boolean {
 const match=direct(id);
 return !match||Object.hasOwn(notes,match[1]);
}
