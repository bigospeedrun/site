// A Big O race whose leader is the best possible value shows one status line under its board title, as /other/quasi-riemann did from
// 2026-11-20 (closedBoards). A race that is open can show a short factual note there (boardNotices). Links in the text are
// [label](https URL); math uses \( \).
// The site server loads this file (chat-knowledge.ts), so it imports no package: the HTML form is in closed-boards-html.ts.
export interface ClosedBoardStatus {label: string; text: string}

const OPENAI_COMMIT = '92b516ef8e2abf66c3db7aa31438d3010bc7956f';
// The second independent rebuild of OpenAI's square_exponent (Carlos Toledo, VERDICT: CERTIFIED, 2026-11-25).
const CERT_MACHINE_COMMIT = '801cd9c19c7dfa3ff339088bebe1e5c1bf07d1cf';

export const closedBoards: Record<string, ClosedBoardStatus> = {
  // Nil, 2026-12-30 (ask 374b9f43): the race is over. We trust OpenAI's lower bound and do not rebuild its Lean proof, so the label
  // names no evidence level and the text says that we have not run it.
  // Why that bound holds in our model (challenges/dft/UniformFourier233.lean in the verifier, DFTProgram; OpenAI: FiniteFourier/
  // Circuit.lean and FourierTheorem.lean). A DFTProgram is a Prog false: the input is of type `c left`, and only add, sub, scale by a
  // scalar and the zero constant make a `c left` value. The product `cross` needs allow = true, and no operation takes a `c left` value
  // to a scalar or an integer, so tests, loop counts and addresses do not depend on the input. For a fixed n a run is a linear circuit
  // over C with at most W(n) gates. OpenAI's circuits allow any coefficients in C and reuse of values, and their bound is for every
  // finite abelian group with N >= 2, so for Z/n: W(n) >= c n sqrt(log n).
  'exact-dft': {
    label: 'Race closed!',
    text: `Josh Alman's \\(O(n\\sqrt{\\log n})\\) is Lean Verified ([PR 454](https://github.com/bigospeedrun/verifier/pull/454)). OpenAI's [preprint](https://github.com/openai/math/tree/${OPENAI_COMMIT}/preprints/The-logarithmic-exponent-of-finite-Fourier-transforms-November-24-2026) proves that linear circuits need at least \\(c\\,n\\sqrt{\\log n}\\) gates for a Fourier transform of length \\(n\\), with a constant \\(c > 0\\). This lower bound holds in the model of this board too, so nobody can do better. OpenAI's [Lean proof](https://github.com/openai/math/blob/${OPENAI_COMMIT}/lean/OAI/LinearAlgebra/FiniteFourier/Main.lean#L17) is public, but we have not run it ourselves. Second place goes to Halit Ziya KARTAL. Their \\(O(n\\sqrt{\\log n}\\,(\\log\\log n)^{\\varepsilon})\\), for every \\(\\varepsilon > 0\\), is Lean Verified and came about 4 hours earlier ([PR 453](https://github.com/bigospeedrun/verifier/pull/453)). Josh Alman's PR names Halit's Logception3 ([PR 450](https://github.com/bigospeedrun/verifier/pull/450)) as a source.`,
  },
};

// A closed Big O race leaves the open Big O table of the landing page for its Closed races group, as a closed Other bounds
// race does (Nil, 2026-11-20). Only the first model of a race carries the closed line, so only that landing row moves.
export const isClosedBoard = (row: {slug: string; modelId?: string}): boolean => row.modelId === undefined && Object.hasOwn(closedBoards, row.slug);

// A short factual note under the board title, for a race that is not closed. Same text form as a closed line. A note has no label.
// matrix-multiplication: closed from 2026-11-25 (Nil, ask 2e93b417) to 2026-12-31, when Nil reopened it for the full running time
// (Discord). The exponent 9/4 stays settled: two independent rebuilds of OpenAI's square_exponent passed. The bound n^(9/4)/2 for each n
// is in the paper only, so the text does not call it Lean Verified. The page explains the score of the factor (ProblemPage.astro).
export const boardNotices: Record<string, string> = {
  // Nil, 2026-12-31 (ask d5712607): the titles of several rows name the Riemann hypothesis or the Dirichlet GRH as hypotheses.
  // Levent Alpöge's Lean proof is Lean Verified on the Quasi-Riemann race (theta = 1/2 for Dirichlet L-functions, which include
  // zeta; two independent public rebuilds, 2026-11-20), so those rows no longer rest on an open question. Same precedent as the
  // critical-line-zeros note in other-bounds.json. We checked no combination of the proofs, and the other sources of each row
  // (unrefereed preprints) stay as they are.
  'integer-factoring-randomized': `The titles of several rows name the Riemann hypothesis or the generalized Riemann hypothesis for Dirichlet \\(L\\)-functions. Both are now proved, by Levent Alpöge. The Lean proof is Lean Verified here through two independent public rebuilds (see the [Quasi-Riemann race](https://bigospeedrun.com/other/quasi-riemann)). So these rows no longer assume an unproved hypothesis. We have not checked the combined proofs ourselves, and some rows also use preprints that no referee has checked.`,
  'matrix-multiplication': `The exponent \\(9/4\\) is settled, but the exact running time is open. OpenAI proves \\(O(n^{9/4+\\varepsilon})\\) for every \\(\\varepsilon > 0\\), but not \\(O(n^{9/4})\\) itself. No exponent below \\(9/4\\) is possible in the model of this board. This is Lean Verified: two independent rebuilds of OpenAI's [Lean proof](https://github.com/openai/math/blob/${OPENAI_COMMIT}/lean/OAI/LinearAlgebra/SpectralBooks/ExactExponent.lean#L11) passed, [our verifier run](https://github.com/bigospeedrun/verifier/actions/runs/45538609390) (with its [stored receipt](https://bigospeedrun.com/sources/matrix-exponent-45538609390-1-source.json)) and [Carlos Toledo's check](https://github.com/carlostoledo1891/cert-machine/tree/${CERT_MACHINE_COMMIT}/corpus/omega-nine-fourths/runs/p1/pod). OpenAI's [preprint](https://github.com/openai/math/tree/${OPENAI_COMMIT}/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026) also states that at least \\(n^{9/4}/2\\) multiplications are needed for every \\(n \\ge 2\\). That bound is from the paper only, and we have not verified it. The goal is now \\(O(n^{9/4})\\) itself. Until somebody reaches it, a result with a smaller factor behind \\(n^{9/4}\\) wins. [Submit a Lean proof](https://github.com/bigospeedrun/verifier#submit).`,
};

export const CLOSED_LINK = /\[([^\]]+)\]\((https:\/\/[^)\s]+)\)/g;

export const closedBoardLinks = (text: string) => [...text.matchAll(CLOSED_LINK)].map(([, label, url]) => ({label, url}));

/** The label as the start of the status line: a colon follows it, but not after "!". */
export const closedBoardLead = (label: string) => label.endsWith('!') ? label : label + ':';

/** The status line as plain text for the chat: each link becomes "label (URL)". */
export const closedBoardText = (status: ClosedBoardStatus) => `${closedBoardLead(status.label)} ${status.text.replace(CLOSED_LINK, '$1 ($2)')}`;
