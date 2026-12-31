// A Big O race whose leader is claimed to be the best possible value shows one status line under its board title, as
// /other/quasi-riemann did from 2026-11-20 (Nil, 2026-11-25, ask 2e93b417: matrix multiplication). The line was Claimed
// until two independent rebuilds of the Lean proof passed; it is Lean Verified since 2026-11-25 (Lead: our verifier run
// and Carlos Toledo's cert-machine). Links in the text are [label](https URL); math uses \( \).
// The site server loads this file (chat-knowledge.ts), so it imports no package: the HTML form is in closed-boards-html.ts.
export interface ClosedBoardStatus {label: string; text: string}

const OPENAI_COMMIT = '92b516ef8e2abf66c3db7aa31438d3010bc7956f';
// The second independent rebuild of OpenAI's square_exponent (Carlos Toledo, VERDICT: CERTIFIED, 2026-11-25).
const CERT_MACHINE_COMMIT = '801cd9c19c7dfa3ff339088bebe1e5c1bf07d1cf';

export const closedBoards: Record<string, ClosedBoardStatus> = {
  'matrix-multiplication': {
    label: 'Race closed! (Lean Verified)',
    text: `OpenAI's [new preprint](https://github.com/openai/math/tree/${OPENAI_COMMIT}/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026) proves that \\(t = 9/4\\) is the best possible exponent for division-free circuits, the model of this board: for each \\(t \\lt 9/4\\), the number of operations is not \\(O(n^t)\\). This matches the \\(9/4\\) upper bound of the leading row. Two independent rebuilds of the [Lean proof](https://github.com/openai/math/blob/${OPENAI_COMMIT}/lean/OAI/LinearAlgebra/SpectralBooks/ExactExponent.lean#L11) passed: [our verifier run](https://github.com/bigospeedrun/verifier/actions/runs/45538609390) (with its [stored receipt](https://bigospeedrun.com/sources/matrix-exponent-45538609390-1-source.json)) and [Carlos Toledo's check](https://github.com/carlostoledo1891/cert-machine/tree/${CERT_MACHINE_COMMIT}/corpus/omega-nine-fourths/runs/p1/pod).`,
  },
};

// A closed Big O race leaves the open Big O table of the landing page for its Closed races group, as a closed Other bounds
// race does (Nil, 2026-11-20). Only the first model of a race carries the closed line, so only that landing row moves.
export const isClosedBoard = (row: {slug: string; modelId?: string}): boolean => row.modelId === undefined && Object.hasOwn(closedBoards, row.slug);

// A short factual note under the board title, for a race that is not closed. Same text form as a closed line. A note has no label.
// exact-dft (Lead, 2026-12-30): the board has a Lean Verified row with an exact 1/2 (verifier PR 454). OpenAI's lower bound would make
// it the best possible kappa, but we have not rebuilt that proof, so the race stays open.
// Why that bound holds in our model (challenges/dft/UniformFourier233.lean in the verifier, DFTProgram; OpenAI: FiniteFourier/
// Circuit.lean and FourierTheorem.lean). A DFTProgram is a Prog false: the input is of type `c left`, and only add, sub, scale by a
// scalar and the zero constant make a `c left` value. The product `cross` needs allow = true, and no operation takes a `c left` value
// to a scalar or an integer, so tests, loop counts and addresses do not depend on the input. For a fixed n a run is a linear circuit
// over C with at most W(n) gates. OpenAI's circuits allow any coefficients in C and reuse of values, and their bound is for every
// finite abelian group with N >= 2, so for Z/n: W(n) >= c n sqrt(log n).
export const boardNotices: Record<string, string> = {
  'exact-dft': `The exact \\(\\kappa = 1/2\\), a bound of \\(O(n\\sqrt{\\log n})\\), is Lean Verified. On this board, only a row with \\(\\kappa > 1/2\\) can beat it: a power of \\(\\log n\\) below \\(1/2\\). OpenAI's [preprint](https://github.com/openai/math/tree/${OPENAI_COMMIT}/preprints/The-logarithmic-exponent-of-finite-Fourier-transforms-November-24-2026) states that linear circuits need at least \\(c\\,N\\sqrt{\\log N}\\) gates for a Fourier transform of length \\(N\\). It counts only the linear gates. Our model also charges indexing and scalar preparation, so if this lower bound holds, it holds in our model too, and no row can have \\(\\kappa > 1/2\\). OpenAI's [Lean proof](https://github.com/openai/math/blob/${OPENAI_COMMIT}/lean/OAI/LinearAlgebra/FiniteFourier/Main.lean#L17) is public, but we have not rebuilt it, so we do not say that the race is over.`,
};

export const CLOSED_LINK = /\[([^\]]+)\]\((https:\/\/[^)\s]+)\)/g;

export const closedBoardLinks = (text: string) => [...text.matchAll(CLOSED_LINK)].map(([, label, url]) => ({label, url}));

/** The status line as plain text for the chat: each link becomes "label (URL)". */
export const closedBoardText = (status: ClosedBoardStatus) => `${status.label}: ${status.text.replace(CLOSED_LINK, '$1 ($2)')}`;
