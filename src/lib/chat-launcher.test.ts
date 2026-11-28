import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import ts from 'typescript';

// site#33: the "Ask" launcher must stay visible while the once-a-minute availability recheck runs.
// The browser script runs here on a small fake DOM; formatReply is not used by these checks.

type Fake = {hidden: boolean; disabled: boolean; value: string; textContent: string; dataset: Record<string, string>;
  focused: number; attrs: Record<string, string>; listeners: Record<string, Array<(e?: unknown) => void>>;
  setAttribute(k: string, v: string): void; focus(): void; addEventListener(t: string, f: (e?: unknown) => void): void;
  querySelector(s: string): Fake | null; querySelectorAll(s: string): Fake[]; classList: {add(): void; remove(): void}};

function element(hidden = false): Fake {
  const el: Fake = {hidden, disabled: false, value: '', textContent: '', dataset: {}, focused: 0, attrs: {}, listeners: {},
    setAttribute(k, v) { el.attrs[k] = v; }, focus() { el.focused++; },
    addEventListener(t, f) { (el.listeners[t] ??= []).push(f); },
    querySelector: () => null, querySelectorAll: () => [], classList: {add() {}, remove() {}}};
  return el;
}

function load() {
  const source = readFileSync(new URL('../scripts/chatbot.ts', import.meta.url), 'utf8');
  const js = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022}}).outputText;
  const parts: Record<string, Fake> = {
    '.bos-chat-panel': element(true), '.bos-chat-toggle': element(true), '.bos-chat-close': element(),
    '.bos-chat-messages': element(), form: element(), input: element(), '.bos-chat-status': element(),
    '.bos-chat-disclosure': element(), '.bos-chat-logging': element(), '.bos-chat-starters': element(),
  };
  parts.form.querySelector = () => element();
  const root = element();
  root.querySelector = (s: string) => parts[s] ?? null;
  const intervals: Array<() => void> = [];
  const replies: Array<(r: unknown) => void> = [];
  const documentListeners: Record<string, Array<() => void>> = {};
  const context = {
    exports: {} as {initChatbot?: () => void},
    require: (name: string) => { assert.equal(name, '../lib/chat-format'); return {formatReply: (t: string) => t}; },
    document: {getElementById: () => root, querySelectorAll: () => [], querySelector: () => null, visibilityState: 'visible',
      addEventListener: (t: string, f: () => void) => { (documentListeners[t] ??= []).push(f); }},
    window: {addEventListener() {}, setInterval: (f: () => void) => { intervals.push(f); return intervals.length; }},
    matchMedia: () => ({matches: false, addEventListener() {}}),
    IntersectionObserver: class { observe() {} },
    AbortSignal,
    fetch: () => new Promise(resolve => replies.push(resolve)),
  };
  runInNewContext(js, context);
  context.exports.initChatbot!();
  return {toggle: parts['.bos-chat-toggle'], tick: () => intervals.forEach(f => f()), replies};
}

const ok = (available: boolean) => ({ok: true, json: async () => ({available, logging: false, stub: false})});
const settle = () => new Promise(resolve => setTimeout(resolve, 0));

test('the launcher stays visible while the periodic availability recheck runs', async () => {
  const chat = load();
  assert.equal(chat.toggle.hidden, true, 'hidden until the first answer');
  chat.replies.shift()!(ok(true)); await settle();
  assert.equal(chat.toggle.hidden, false, 'shown after an available answer');
  chat.tick(); await settle();
  assert.equal(chat.replies.length, 1, 'the recheck sent one request');
  assert.equal(chat.toggle.hidden, false, 'still shown while the recheck waits');
  chat.replies.shift()!(ok(true)); await settle();
  assert.equal(chat.toggle.hidden, false, 'still shown after the recheck');
});

test('the launcher hides when a recheck says unavailable or fails', async () => {
  for (const reply of [ok(false), {ok: false, json: async () => ({})}]) {
    const chat = load();
    chat.replies.shift()!(ok(true)); await settle();
    chat.tick(); await settle();
    chat.replies.shift()!(reply); await settle();
    assert.equal(chat.toggle.hidden, true);
  }
});
