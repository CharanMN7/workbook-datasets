# Data card: synthetic GitHub API sample (repo-health project)

**Synthetic.** Nothing in this folder is real. The organisation `wb-synth`, its six repositories, every login and every timestamp were made up by `make_sample.py` in this folder (seed 20261221) on 22 Dec 2026. Any resemblance to a real account is an accident.

## What it is

| | |
|---|---|
| Used by | Level 3 project "GitHub repo-health index" (`proj-repo-health`), milestones 2 to 4 |
| Shape | The objects keep the shape of GitHub's REST API responses, with only the fields the project uses: `issues.json` like `GET /repos/{owner}/{repo}/issues?state=all&since=…`, `issue_comments.json` like `GET /repos/{owner}/{repo}/issues/comments?since=…`, `commits.json` like `GET /repos/{owner}/{repo}/commits?since=…`. `scorecard.json` has the shape of the OpenSSF Scorecard API's answer (`GET https://api.scorecard.dev/projects/github.com/{owner}/{repo}`), with fewer checks. |
| Window | "Fetched" at 00:00 UTC on Monday 21 Dec 2026, with `since=2026-09-28T00:00:00Z`: twelve weeks, Monday 28 Sep to Sunday 20 Dec 2026 |
| Files | `issues.json` (234 objects), `issue_comments.json` (342), `commits.json` (491), `scorecard.json` (5), each under 150 KB |
| Licence | Made for the workbook and published with it, like the rest of the course |

## Repositories

| Repository | What it's made to show |
|---|---|
| `wb-synth/chai-queue` | Four maintainers, quick replies, most pull requests merged |
| `wb-synth/kirana-ledger` | One maintainer who does nearly all the work and replies slowly |
| `wb-synth/tiffin-api` | Replies come, but most outside pull requests are closed without merging |
| `wb-synth/rangoli-charts` | A bot comments on every pull request within minutes, and a dependency bot makes over half the commits |
| `wb-synth/mandi-parser` | Quiet: some weeks have no activity at all |
| `wb-synth/upi-mock` | Abandoned: issues arrive, nobody answers, no commits; Scorecard has no result for it |

## What's odd about it, on purpose

1. **One issue arrives twice.** In real paging, an item updated while you page can move between pages. Here one `chai-queue` issue appears twice with the same `id`; the copy with the later `updated_at` is the current one.
2. **`since` filters on `updated_at`, not `created_at`.** Each active repository has two issues created before the window that are in the file only because someone commented on them inside it.
3. **Pull requests are issues.** An object with a `pull_request` key is a pull request; `pull_request.merged_at` is empty if it was closed without merging.
4. **Not every comment is a response.** Authors comment on their own issues, outsiders chime in, and `github-actions[bot]` (`user.type` is `Bot`) comments on every `rangoli-charts` pull request within minutes.
5. **Not every commit has an account.** Some commit objects have `"author": null`, as the real API does when a commit's email isn't linked to a GitHub account.
6. **Bots commit.** `dependabot[bot]` made 75 of `rangoli-charts`' 136 commits.
7. **Weeks with nothing in them are missing.** `mandi-parser` has weeks with no issues, comments or commits; a weekly table has to put zeros there itself.
8. **Not every repository has a Scorecard result,** and the checks' scores include `-1`, which Scorecard uses for an inconclusive check.

## Remake it

```bash
python make_sample.py
```
