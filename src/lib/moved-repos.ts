// Source repositories that their owner merged into another one and deleted (data/moved-repos.json): GitHub does not redirect
// the old name. A receipt keeps the repository name that the check used; the page links the new one.
type MovedRepos = Record<string, string>;
const GITHUB = 'https://github.com/';
export function movedRepoUrl(url: string | undefined, moved: MovedRepos): string | undefined {
  const old = url?.startsWith(GITHUB) ? url.slice(GITHUB.length).toLowerCase() : undefined;
  const entry = Object.entries(moved).find(([name]) => name.toLowerCase() === old);
  return entry && GITHUB + entry[1];
}
