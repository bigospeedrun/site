// The credit name of a GitHub account that asked for one in place of its profile name, by lowercase login. The pages
// use it for every credit of that login; scripts/refresh-authors.mjs keeps writing the GitHub name to
// author-profiles.json, which no page shows for these logins. darkhipo: a shared account whose work is done by an AI
// agent swarm (site#15, Lead decision 2026-11-05). jv1000: the paper and README name the author Jennifer Voitle, the GitHub
// profile says UltrontheCat (Lead decision 2026-11-06: credit follows the paper).
// adam4224: the paper, the README and formalization.yaml name the author Adam Brown; the GitHub profile has no name,
// so the site would fall back to the login (checked 2026-12-16).
// rasmusrahbekoestergaard-new: his 3SUM.md and prove2.me (the block sensitivity row) name him Rasmus Østergaard; the
// GitHub profile has no name, so verifier #408 showed and posted the login (Lead decision 2026-12-19: same name on both boards).
// josephbebel: verifier PR #444 says "Submitted by Joseph Bebel (GitHub josephbebel)" and the quasi-Riemann row has that name; the
// GitHub profile has no name.
// jalman: the GitHub profile and verifier PR #454 both name the author Josh Alman. The profile is not in author-profiles.json
// before the first listed row, so without this entry the first record post would show the login, and nobody can change a post.
// skudo492: pinned to the login. Verifier #480 says "Credit for this entry goes to skudo492", and the files use the same name; the GitHub profile shows another name (Lead decision 2027-01-01).
// virgito: pinned to the login, so that a new name in the GitHub profile does not show before we confirm the author (Lead decision 2027-01-01, verifier #474).
// lamkappa: the README of verifier #456 and the page of the paper (3sum/word-ram/v2) give the name Chang Xu; the GitHub profile says ChangXu.
// nlebedev: the README of NLebedev/ptf-sensitivity names the author Nikita Lebedev, as our notes do; the GitHub profile says Nick Lebedev (checked 2027-01-01, verifier #369).
export const creditNames: Record<string, string> = {adam4224: 'Adam Brown', darkhipo: 'MultiAgency swarm', jalman: 'Josh Alman', josephbebel: 'Joseph Bebel', jv1000: 'Jennifer Voitle', lamkappa: 'Chang Xu', nlebedev: 'Nikita Lebedev',
 'rasmusrahbekoestergaard-new': 'Rasmus Østergaard', skudo492: 'skudo492', slitsey: 'S. Litsey', virgito: 'virgito'};

// The names that reviewed credit notes give to GitHub accounts (data/direct-notes.json credit.accounts), by lowercase login, in place of
// the profile name on every row of the account (verifier #408, 2026-12-19: the note named the author, the row showed the login). A note
// that repeats the login knows no name. A note gives an account a full name only when the person wrote it in public for this work: README,
// NOTICE, paper, issue, commit or profile (Lead, 2027-01-02). fringewidth: the commits of their proofs (three-sum-lean 4a4a98e6, exact-dft-lean
// 4263d8fa) and the page their GitHub profile links. onlypositivetravelvibes-dotcom: displayName of their own submission of the credited result
// (josusanmartin/riemann e55fbb7f, novarax-titan20-simple-rerounded-factors). creditNames comes first. profile-name.test.ts checks that no two notes disagree.
type CreditNote = {credit?: {accounts?: Record<string, string>}};
export function reviewedNames(notes: Record<string, CreditNote>): Record<string, string> {
 const names: Record<string, string> = {};
 for (const note of Object.values(notes)) for (const [name, url] of Object.entries(note.credit?.accounts ?? {})) {
  const login = url.match(/^https:\/\/github\.com\/([A-Za-z0-9-]+)\/?$/)?.[1].toLowerCase();
  if (login && name.toLowerCase() !== login) names[login] = name;
 }
 return names;
}

// A GitHub profile name with no letter or digit (for example "-" or "...") is not a name: use the login.
export function profileName(name: unknown, login: string): string {
 const trimmed = typeof name === 'string' ? name.trim() : '';
 return /[\p{L}\p{N}]/u.test(trimmed) ? trimmed : login;
}
