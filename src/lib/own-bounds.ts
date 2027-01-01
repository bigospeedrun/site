// The best bound that a row's own submitted commit proves (Nil and Lead, 2027-01-01), when it is finer than the form of the board's
// key. Not a later commit and not a paper. A Lean Verified row shows it only after our own check of exactly this bound passed
// (`receipt`: the branch-only run against challenges/dft/OwnBound*.lean of the verifier); until then the row keeps its board bound.
// A Claimed row shows the form that its author states (`stated`). The key of the row, its rank, the record line and the posts do not
// change: the finer bounds keep the order of the keys (docs: ~/nil/bigospeedrun-notes/dft-own-bounds-step1-2027-01-01.md).
// direct-pr-450 shows the author's short form (2027-01-01). Our check is for the factors ceil(log2)^m(n) - 1, and the two products are
// equal up to a constant factor (proof: ~/nil/bigospeedrun-notes/dft-logception3-short-form-2027-01-01.md). The base 2 matters: with
// another base the product changes by a factor c^(log* n).
// `plotAs`: the place in the plot, when the finer bound has another band than the key (bound-classes.ts PlotAs).
import type {PlotAs} from './bound-classes.ts';

// `paper`: the author's own paper on this bound, linked as not checked by us (author's wish, #453, 2027-01-01).
// short: the same bound for phones, without \left and \right, so that KaTeX can break the line after each \cdot.
export interface OwnBound {tex: string; short?: string; receipt?: string; stated?: true; plotAs?: PlotAs; paper?: string}

const root = 'n\\sqrt{\\log n}';
export const ownBounds: Readonly<Record<string, Readonly<Record<string, OwnBound>>>> = {
 'exact-dft': {
  'direct-pr-367': {tex: `O\\left(${root}\\,(\\log\\log n)^{5/2}\\,e^{\\sqrt{\\log\\log\\log n}}\\right)`, short: `O(${root}\\cdot(\\log\\log n)^{5/2}\\cdot e^{\\sqrt{\\log\\log\\log n}})`, plotAs: {kExponent: '5/2', kRelation: 'endpoint'}, receipt: 'https://github.com/bigospeedrun/verifier/actions/runs/53149854933'},
  'direct-issue-397': {tex: `O\\left(${root}\\,(\\log\\log n)^{5/2}\\,e^{c\\,(\\log\\log\\log\\log n)^{2}}\\right),\\ c>\\frac{5}{4\\ln 2}`, short: `O(${root}\\cdot(\\log\\log n)^{5/2}\\cdot e^{c\\,(\\log\\log\\log\\log n)^{2}}),\\ c>\\frac{5}{4\\ln 2}`, receipt: 'https://github.com/bigospeedrun/verifier/actions/runs/53149859064'},
  'direct-pr-398': {tex: `O\\left(${root}\\cdot\\log^{\\circ 2}n\\cdot\\left(\\log^{\\circ 3}n\\right)^{\\sum_{m\\ge 4}\\log^{\\circ m}n}\\right)`, short: `O(${root}\\cdot\\log^{\\circ 2}n\\cdot(\\log^{\\circ 3}n)^{\\sum_{m\\ge 4}\\log^{\\circ m}n})`, receipt: 'https://github.com/bigospeedrun/verifier/actions/runs/53147509441'},
  'direct-pr-440': {tex: `O\\left(${root}\\cdot\\log^{\\circ 2}n\\cdot\\left(\\log^{\\circ 3}n\\right)^{\\sum_{m\\ge 4}\\log^{\\circ m}n}\\right)`, short: `O(${root}\\cdot\\log^{\\circ 2}n\\cdot(\\log^{\\circ 3}n)^{\\sum_{m\\ge 4}\\log^{\\circ m}n})`, stated: true},
  'direct-pr-450': {tex: `O\\left(n\\sqrt{\\textstyle\\prod_{m\\ge 1}\\log^{\\circ m}n}\\cdot 2^{69\\log^{*}n}\\right)`, short: `O(n\\cdot\\sqrt{\\textstyle\\prod_{m\\ge 1}\\log^{\\circ m}n}\\cdot 2^{69\\log^{*}n})`, receipt: 'https://github.com/bigospeedrun/verifier/actions/runs/53149864664'},
  'direct-pr-453': {tex: `O\\left(${root}\\cdot 2^{69\\log^{*}n}\\right)`, plotAs: {logStar: '69'}, receipt: 'https://github.com/bigospeedrun/verifier/actions/runs/53149870637', paper: 'https://github.com/user-attachments/files/37027721/Logception4-Guided.pdf'},
 },
};

// The own bound that a row shows now, or undefined.
export function shownOwnBound(slug: string, id: string): OwnBound | undefined {
 const own = ownBounds[slug]?.[id];
 return own && (own.receipt || own.stated) ? own : undefined;
}
