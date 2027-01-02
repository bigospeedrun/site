import type {ChatKnowledge} from './chat-knowledge.ts';

// The site facts as the chat model reads them. The public /chat-knowledge.json keeps every field: the race board and the
// dead-man check read it. The size counts here because these facts go out with every visitor message (task 372569d3).
export const FACTS_WARN_BYTES = 240_000;
export const FACTS_CAP_BYTES = 250_000;
export interface FactsSize {bytes: number; cut: string[]; overCap: boolean}

type Leader = {id: string; comparisonNote?: unknown; dateMeaning?: unknown; sources?: unknown[]};
type Facts = Omit<ChatKnowledge, 'factsSize'>;
const leaders = (facts: Facts) => facts.problems.flatMap(p => [p.current, ...Object.values(p.currentByEvidence)]) as Leader[][];

// Record history after the newest lines of each race: the first detail to go.
const keepHistory = (lines: number) => ({name: `record history after the newest ${lines} lines`, apply: (facts: Facts) => [...facts.problems, ...facts.otherBounds.rows].forEach(r => {
  const out = (r.recordHistory?.length ?? 0) - lines;
  if (out > 0) { r.recordHistory = r.recordHistory!.slice(0, lines); r.olderRecords = (r.olderRecords ?? 0) + out; }
})});

// What goes out while the facts are over the cap, in this order. A leader always keeps its bound, evidence level, authors,
// date, assumptions and first two sources.
const cuts: {name: string; apply: (facts: Facts) => void}[] = [
  keepHistory(20), keepHistory(5),
  {name: 'comparisonNote and dateMeaning', apply: facts => leaders(facts).flat().forEach(r => { delete r.comparisonNote; delete r.dateMeaning; })},
  {name: 'sources after the first two', apply: facts => leaders(facts).flat().forEach(r => { if (r.sources) r.sources = r.sources.slice(0, 2); })},
  {name: 'rulesSummary', apply: facts => facts.problems.forEach(p => (p.repositories as {rulesSummary?: unknown}[]).forEach(r => { delete r.rulesSummary; }))},
];

// A leader of an evidence level that also stands in `current` is there a second time: only its id stays. The prompt says so.
function dropCopies(facts: Facts) {
  for (const p of facts.problems) {
    const current = new Map((p.current as Leader[]).map(r => [r.id, JSON.stringify(r)]));
    for (const [level, rows] of Object.entries(p.currentByEvidence))
      p.currentByEvidence[level] = (rows as Leader[]).map(r => current.get(r.id) === JSON.stringify(r) ? {id: r.id} : r);
  }
}

export function chatFacts(knowledge: ChatKnowledge, cap = FACTS_CAP_BYTES): {text: string; size: FactsSize} {
  const {factsSize: _, ...rest} = knowledge;
  const facts: Facts = structuredClone(rest);
  dropCopies(facts);
  const bytes = (text: string) => new TextEncoder().encode(text).length;
  let text = JSON.stringify(facts);
  const cut: string[] = [];
  for (const step of cuts) {
    if (bytes(text) <= cap) break;
    step.apply(facts); cut.push(step.name); text = JSON.stringify(facts);
  }
  return {text, size: {bytes: bytes(text), cut, overCap: bytes(text) > cap}};
}
