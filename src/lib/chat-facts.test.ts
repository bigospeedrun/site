import {test} from 'node:test';
import assert from 'node:assert/strict';
import {chatFacts} from './chat-facts.ts';
import {createKnowledge, type ChatKnowledge} from './chat-knowledge.ts';

const leader = (id: string) => ({id, bound: 'O(n^{1.9})', evidence: 'Claimed', authors: ['A. Author'], date: '2026-10-10', dateMeaning: 'Published', assumptions: 'None',
  comparisonNote: 'A note. '.repeat(20), sources: [1, 2, 3, 4].map(n => ({url: `https://example.org/${id}/${n}`}))});
const history = Array.from({length: 25}, (_, i) => `2026-10-${String(30 - i)} | O(n^1.9) | A. Author | C`);
const made = (): ChatKnowledge => ({...createKnowledge([], '2026-10-10'), problems: [{path: '/apsp', title: 'APSP', name: 'APSP', scope: '', baseline: null, updatedAt: '2026-10-10',
  current: [leader('first')], currentByEvidence: {Claimed: [leader('first')], 'Lean Verified': [leader('second')]}, recordHistory: history, olderRecords: 2,
  repositories: [{name: 'x/y', rules: 'https://example.org/rules', rulesSummary: {summary: 'Rules. '.repeat(20)}}]}]});
const read = (knowledge: ChatKnowledge, cap?: number) => { const {text, size} = chatFacts(knowledge, cap); return {size, facts: JSON.parse(text)}; };

test('a leader that stands in current appears once, a different leader stays whole, and the public facts do not change', () => {
  const knowledge = made(), before = JSON.stringify(knowledge), {facts, size} = read(knowledge);
  assert.deepEqual(facts.problems[0].currentByEvidence, {Claimed: [{id: 'first'}], 'Lean Verified': [leader('second')]});
  assert.deepEqual(facts.problems[0].current, [leader('first')]);
  assert.deepEqual(size.cut, []); assert.equal(size.overCap, false);
  assert.equal(JSON.stringify(knowledge), before);
  // The same id with other facts is not a copy.
  knowledge.problems[0].currentByEvidence.Claimed = [{...leader('first'), bound: 'O(n^{1.8})'}];
  assert.equal(read(knowledge).facts.problems[0].currentByEvidence.Claimed[0].bound, 'O(n^{1.8})');
});

test('over the cap, fields go out in the fixed order and only as far as needed; the facts of a leader never do', () => {
  const full = read(made()).size.bytes, order = ['record history after the newest 20 lines', 'record history after the newest 5 lines', 'comparisonNote and dateMeaning', 'sources after the first two', 'rulesSummary'];
  assert.deepEqual(read(made(), full).size.cut, [], 'exactly at the cap nothing goes out');
  let cap = full - 1;
  for (let n = 1; n <= order.length; n++) {
    const {size} = read(made(), cap);
    assert.deepEqual(size.cut, order.slice(0, n)); assert.equal(size.overCap, false); cap = size.bytes - 1;
  }
  const {size, facts} = read(made(), cap);
  assert.deepEqual(size.cut, order); assert.equal(size.overCap, true);
  const {dateMeaning: _, comparisonNote: __, ...kept} = leader('first');
  assert.deepEqual(facts.problems[0].current, [{...kept, sources: kept.sources.slice(0, 2)}]);
  assert.deepEqual(facts.problems[0].recordHistory, history.slice(0, 5)); assert.equal(facts.problems[0].olderRecords, 22);
  assert.equal(facts.problems[0].repositories[0].rules, 'https://example.org/rules');
});

test('the size report of the build does not go to the model', () => {
  const knowledge = {...made(), factsSize: {bytes: 1, cut: [], overCap: false}};
  assert.doesNotMatch(chatFacts(knowledge).text, /factsSize/);
});
