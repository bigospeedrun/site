// A plain-words view of a proof check receipt (public/sources/*.json). The receipts come in a few shapes:
// verifier runs on an issue or a pull request (a short receipt that points at a source receipt with the
// full envelope), maintainer reruns of results from the OpenAI release (a binding plus the run), and
// older hand-written receipts. Every field is optional; the page shows only what the receipt says.

// 'not_run': the verifier did not run this check on purpose (nanoda only: a check chain, or a profile that turns nanoda off).
export type CheckState = 'passed' | 'failed' | 'pending' | 'not_run';

export interface ReceiptView {
  passed: boolean;
  checkedAt?: string;
  // The verifier's own one-line result, when the receipt has one.
  summary?: string;
  // What the receipt says it covers (older receipts).
  scope?: string;
  statement: {file?: string; sha256?: string; commit?: string};
  source: {repo?: string; commit?: string; subdir?: string};
  theorems: string[];
  toolchain?: string;
  // 'passed', 'failed', 'pending' (the check had not finished when the receipt was made) or
  // undefined when the receipt does not say.
  leanKernel?: CheckState;
  nanoda?: CheckState;
  // Why nanoda did not run, when nanoda is 'not_run': the problem's verifier profile turns it off, or a check chain ran.
  nanodaNotRun?: 'profile' | 'chain';
  // True only when the receipt itself names Comparator (an exit code, an acceptance reason or its scope text).
  comparator: boolean;
  // True when the verifier ran the comparator built into Lean (`lake comparator`, Lean v4.35.0 and later) in place of
  // the standalone Comparator: the receipt's Lean check has checker 'incore' (verifier task 49290141).
  incore: boolean;
  axioms: {status?: CheckState; reported: string[]; allowed: string[]};
  links: {run?: string; issue?: string; pullRequest?: string; verifierCommit?: string};
  files: {label: string; path: string}[];
}

type Json = any;
const pick = (...values: unknown[]) => values.find(v => v !== undefined && v !== null && v !== '');
const text = (value: unknown): string | undefined => typeof value === 'string' && value ? value : undefined;
const list = (value: unknown): string[] => Array.isArray(value) ? value.filter((x): x is string => typeof x === 'string') : [];
const status = (value: unknown): CheckState | undefined => {
  if (typeof value !== 'string') return undefined;
  if (/^(passed|accepted|ok|success)$/i.test(value)) return 'passed';
  if (/^(failed|rejected|error)$/i.test(value)) return 'failed';
  if (/^(pending|advisory_queued|queued|running|incomplete)$/i.test(value)) return 'pending';
  return undefined;
};

// The verifier's one-line result, for a receipt with no structured fields. Only whole clauses count:
// 'Lean and nanoda passed; permitted-axiom audit passed', 'Lean and permitted-axiom audit passed; nanoda
// advisory check pending', 'Lean failed; nanoda passed'. A clause that is not recognised says nothing.
function fromDescription(description: string | undefined) {
  const found: {lean?: CheckState; nanoda?: CheckState; nanodaNotRun?: 'profile' | 'chain'; axioms?: CheckState} = {};
  for (const clause of (description ?? '').split(/;\s*/)) {
    const c = clause.trim().toLowerCase();
    if (c === 'lean and nanoda passed') { found.lean = 'passed'; found.nanoda = 'passed'; }
    else if (c === 'lean and permitted-axiom audit passed') { found.lean = 'passed'; found.axioms = 'passed'; }
    else if (c === 'lean passed') found.lean = 'passed';
    else if (c === 'lean failed') found.lean = 'failed';
    else if (c === 'nanoda passed') found.nanoda = 'passed';
    else if (c === 'nanoda failed') found.nanoda = 'failed';
    else if (/^nanoda (advisory )?check pending$/.test(c)) found.nanoda = 'pending';
    else if (c === 'nanoda not run (profile)') { found.nanoda = 'not_run'; found.nanodaNotRun = 'profile'; }
    else if (c === 'nanoda incomplete: not_run_chain') { found.nanoda = 'not_run'; found.nanodaNotRun = 'chain'; }
    else if (c === 'permitted-axiom audit passed') found.axioms = 'passed';
    else if (c === 'permitted-axiom audit failed') found.axioms = 'failed';
  }
  return found;
}

/** The page slug of a receipt path such as sources/direct-issue-18-39196965603-1.json. */
export const receiptSlug = (path: string): string => path.replace(/^\/+/, '').split('/').pop()!.replace(/\.json$/, '');
/** The site page of a receipt. */
export const receiptPageUrl = (path: string): string => '/receipts/' + receiptSlug(path);

export function receiptView(receipt: Json, source: Json | undefined, path: string): ReceiptView {
  const envelope: Json = source?.envelope, binding: Json = source?.binding;
  const verifying: Json = envelope?.receipt;
  const profile: Json = verifying?.profile ?? binding?.profile;
  const request: Json = verifying?.request?.direct_submission ?? envelope?.submission ?? envelope?.request?.submission;
  const description = text(pick(receipt.description, receipt.summary));
  // The structured fields win. The description is read only for a receipt that has none of them.
  const structured = Boolean(verifying?.kernels) || [receipt.lean_kernel, receipt.nanoda, receipt.second_kernel].some(v => v !== undefined);
  const words = structured ? {} : fromDescription(description);
  const lean = status(pick(verifying?.kernels?.lean?.status, receipt.lean_kernel)) ?? words.lean;
  // The verifier writes a nanoda pass that it did not run as incomplete with a reason (not_run_profile, not_run_chain).
  // Only an incomplete status counts: a rejected nanoda with such a reason still shows "did not accept".
  const nanodaReason = verifying?.kernels?.nanoda?.status === 'incomplete' ? text(verifying?.kernels?.nanoda?.reason) : undefined;
  const nanodaNotRun = structured ? ({not_run_profile: 'profile', not_run_chain: 'chain'} as const)[nanodaReason as 'not_run_profile'] : words.nanodaNotRun;
  const nanoda = nanodaNotRun ? 'not_run' : status(pick(verifying?.kernels?.nanoda?.status, receipt.nanoda, receipt.second_kernel?.state)) ?? words.nanoda;
  const reportedByTheorem: Json = pick(verifying?.axiom_audit?.reported_axioms, receipt.axiom_audit) ?? {};
  const reported = [...new Set(Object.values(reportedByTheorem).flatMap(list))];
  const axiomStatus = status(verifying?.axiom_audit?.status) ?? (structured ? undefined : words.axioms);
  const recorded = status(pick(receipt.status, receipt.state));
  const url = (value: unknown) => { const v = text(value); return v?.startsWith('https://') ? v : undefined; };
  const files: ReceiptView['files'] = [{label: 'This receipt (JSON)', path}];
  for (const [label, key] of [['Source receipt (JSON)', 'source_receipt_path'], ['Receipt archive with the logs', 'artifact_path'], ['Check log', 'log_path']] as const) {
    const file = text(receipt[key]);
    if (file && !/^\[/.test(file)) files.push({label, path: file});
  }
  return {
    passed: recorded === 'passed',
    checkedAt: text(pick(receipt.checked_at, envelope?.checked_at)),
    summary: description,
    scope: text(receipt.scope),
    statement: {
      file: text(pick(envelope?.challenge?.file, profile?.challenge_file, verifying?.request?.challenge_file)),
      sha256: text(pick(envelope?.challenge?.sha256, profile?.challenge_sha256, receipt.statement_sha256, receipt.spec_sha256)),
      commit: text(pick(envelope?.challenge?.upstream_commit, profile?.upstream_commit, receipt.upstream_commit)),
    },
    source: {
      repo: url(pick(request?.repo_url, binding?.repo_url, verifying?.request?.repo_url)),
      commit: text(pick(request?.commit, binding?.commit, receipt.source_commit)),
      subdir: text(pick(request?.source_subdir, profile?.source_subdir)),
    },
    theorems: list(pick(verifying?.theorem_names, envelope?.theorem_names, profile?.theorem_names, receipt.targets)),
    toolchain: text(pick(profile?.lean_toolchain, verifying?.request?.lean_toolchain)),
    leanKernel: lean,
    nanoda,
    nanodaNotRun,
    comparator: receipt.comparator_exit_code === 0 || verifying?.kernels?.lean?.reason === 'comparator_acceptance' || /\bcomparator\b/i.test(`${receipt.scope ?? ''} ${description ?? ''}`),
    incore: verifying?.kernels?.lean?.checker === 'incore',
    axioms: {status: axiomStatus, reported, allowed: list(profile?.permitted_axioms)},
    links: {
      run: url(pick(receipt.receipt_url, receipt.run_url, envelope?.run_url, binding && source?.run?.html_url)),
      issue: url(envelope?.issue_url),
      pullRequest: url(pick(envelope?.request?.pr_url)),
      verifierCommit: text(pick(verifying?.verifier_commit, envelope?.verifier_commit, receipt.verifier_commit)),
    },
    files,
  };
}
