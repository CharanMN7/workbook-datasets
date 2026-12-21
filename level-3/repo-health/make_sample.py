"""Make the synthetic GitHub API sample for the repo-health project (Level 3).

Everything here is invented: the organisation, the repositories, the people and
every timestamp. The objects keep the shape of GitHub's REST API responses
(issues, issue comments, commits) and of the OpenSSF Scorecard API, with only
the fields the project uses. Run with Python 3.12 or later; the seed makes the
output the same every time.

    python make_sample.py
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 20261221
OUT = Path(__file__).parent
API = "https://api.github.com/repos"
ORG = "wb-synth"
UTC = timezone.utc
WINDOW_START = datetime(2026, 9, 28, tzinfo=UTC)   # a Monday
SNAPSHOT = datetime(2026, 12, 21, tzinfo=UTC)      # fetched at 00:00 UTC on Monday 21 Dec 2026
WEEKS = 12

# name: (maintainers with their association, items a week, share that are PRs,
#        maintainer reply probability, mean reply hours, merge probability for
#        outside PRs, commits a week, commit weights by maintainer, bot commit share)
REPOS = {
    "chai-queue":     dict(maint={"anil-k": "OWNER", "bela-s": "MEMBER", "chen-w": "MEMBER", "dana-r": "MEMBER"},
                           rate=7, pr=0.5, reply=0.95, reply_h=6, merge=0.8, commits=14, weights=[4, 3, 3, 2], bot=0.0, quiet=[]),
    "kirana-ledger":  dict(maint={"farid-n": "OWNER"},
                           rate=3, pr=0.4, reply=0.55, reply_h=70, merge=0.5, commits=6, weights=[1], bot=0.0, quiet=[]),
    "tiffin-api":     dict(maint={"gita-p": "OWNER", "hari-v": "MEMBER"},
                           rate=4, pr=0.6, reply=0.9, reply_h=12, merge=0.2, commits=8, weights=[3, 2], bot=0.0, quiet=[]),
    "rangoli-charts": dict(maint={"ira-m": "OWNER", "jay-t": "COLLABORATOR", "kiran-s": "MEMBER"},
                           rate=3, pr=0.6, reply=0.85, reply_h=20, merge=0.7, commits=10, weights=[1, 1, 1], bot=0.6, quiet=[]),
    "mandi-parser":   dict(maint={"kavi-l": "OWNER", "lata-d": "MEMBER", "mohan-b": "MEMBER"},
                           rate=1.2, pr=0.5, reply=0.9, reply_h=30, merge=0.75, commits=3, weights=[2, 1, 1], bot=0.0, quiet=[3, 4, 8]),
    "upi-mock":       dict(maint={"nina-o": "OWNER"},
                           rate=1, pr=0.3, reply=0.0, reply_h=0, merge=0.0, commits=0, weights=[1], bot=0.0, quiet=[]),
}
OUTSIDERS = [f"user-{i:03d}" for i in range(1, 91)]


def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def user(login):
    return {"login": login, "type": "Bot" if login.endswith("[bot]") else "User"}


def poisson(rng, lam):
    # Knuth's method; fine for small rates
    if lam <= 0:
        return 0
    l, k, p = pow(2.718281828459045, -lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def main():
    rng = random.Random(SEED)
    issues, comments, commits = [], [], []
    next_issue_id, next_comment_id = 4_000_000_001, 9_000_000_001

    for name, cfg in REPOS.items():
        repo_url = f"{API}/{ORG}/{name}"
        maints = list(cfg["maint"])
        number = 100 + rng.randrange(50)

        def add_comment(item, at, login, assoc):
            nonlocal next_comment_id
            if at >= SNAPSHOT:
                return None
            c = {
                "id": next_comment_id,
                "issue_url": f"{repo_url}/issues/{item['number']}",
                "user": user(login),
                "author_association": assoc,
                "created_at": iso(at),
                "updated_at": iso(at),
            }
            next_comment_id += 1
            comments.append(c)
            return c

        # two old items, created before the window, that get a comment inside it
        for k in range(2 if name != "upi-mock" else 0):
            number += 1
            created = WINDOW_START - timedelta(days=40 + 9 * k, hours=rng.randrange(24))
            item = {
                "id": next_issue_id, "number": number, "title": f"Old question {k + 1}",
                "user": user(rng.choice(OUTSIDERS)), "state": "open", "state_reason": None,
                "author_association": "NONE", "comments": 0,
                "created_at": iso(created), "updated_at": iso(created), "closed_at": None,
                "repository_url": repo_url,
            }
            next_issue_id += 1
            at = WINDOW_START + timedelta(days=3 + 20 * k, hours=rng.randrange(24))
            m = rng.choice(maints)
            add_comment(item, at, m, cfg["maint"][m])
            item["comments"] = 1
            item["updated_at"] = iso(at)
            issues.append(item)

        for w in range(WEEKS):
            week_start = WINDOW_START + timedelta(weeks=w)
            n_items = 0 if w in cfg["quiet"] else poisson(rng, cfg["rate"])
            for _ in range(n_items):
                number += 1
                created = week_start + timedelta(seconds=rng.randrange(7 * 24 * 3600))
                is_pr = rng.random() < cfg["pr"]
                by_maint = rng.random() < (0.35 if is_pr else 0.15)
                if by_maint:
                    login = rng.choice(maints)
                    assoc = cfg["maint"][login]
                else:
                    login = rng.choice(OUTSIDERS)
                    assoc = rng.choice(["NONE", "NONE", "CONTRIBUTOR"] if not is_pr else ["FIRST_TIME_CONTRIBUTOR", "CONTRIBUTOR", "NONE"])
                item = {
                    "id": next_issue_id, "number": number,
                    "title": ("Fix " if is_pr else "Bug: ") + rng.choice(["timeout on retry", "wrong total", "empty page", "date parsing", "docs typo", "slow export", "crash on start"]),
                    "user": user(login), "state": "open", "state_reason": None,
                    "author_association": assoc, "comments": 0,
                    "created_at": iso(created), "updated_at": iso(created), "closed_at": None,
                    "repository_url": repo_url,
                }
                next_issue_id += 1
                last = created
                n_comments = 0

                # a bot comments on every pull request in rangoli-charts within minutes
                if is_pr and name == "rangoli-charts":
                    c = add_comment(item, created + timedelta(minutes=2 + rng.randrange(5)), "github-actions[bot]", "NONE")
                    if c:
                        n_comments += 1
                        last = max(last, created + timedelta(minutes=2))
                # sometimes the author adds to their own issue first
                if not by_maint and rng.random() < 0.25:
                    at = created + timedelta(minutes=10 + rng.randrange(600))
                    if add_comment(item, at, login, assoc):
                        n_comments += 1
                        last = max(last, at)
                # sometimes another outsider chimes in
                if rng.random() < 0.3:
                    at = created + timedelta(hours=1 + rng.randrange(48))
                    if add_comment(item, at, rng.choice(OUTSIDERS), "NONE"):
                        n_comments += 1
                        last = max(last, at)
                # a maintainer replies, unless the author is a maintainer
                replied_at = None
                if not by_maint and rng.random() < cfg["reply"]:
                    hours = rng.expovariate(1 / cfg["reply_h"])
                    replied_at = created + timedelta(hours=hours)
                    m = rng.choice(maints)
                    if add_comment(item, replied_at, m, cfg["maint"][m]):
                        n_comments += 1
                        last = max(last, replied_at)
                    else:
                        replied_at = None
                    if replied_at and rng.random() < 0.5:
                        at = replied_at + timedelta(hours=2 + rng.randrange(30))
                        m = rng.choice(maints)
                        if add_comment(item, at, m, cfg["maint"][m]):
                            n_comments += 1
                            last = max(last, at)

                # closing
                closed_at = None
                merged_at = None
                if is_pr:
                    if by_maint or replied_at:
                        p_merge = 0.95 if by_maint else cfg["merge"]
                        if rng.random() < 0.9:
                            closed_at = (replied_at or created) + timedelta(hours=1 + rng.expovariate(1 / 30))
                            if rng.random() < p_merge:
                                merged_at = closed_at
                elif replied_at and rng.random() < 0.7:
                    closed_at = replied_at + timedelta(hours=1 + rng.expovariate(1 / 40))
                if closed_at and closed_at < SNAPSHOT:
                    item["state"] = "closed"
                    item["closed_at"] = iso(closed_at)
                    item["state_reason"] = None if is_pr else "completed"
                    last = max(last, closed_at)
                else:
                    merged_at = None
                if is_pr:
                    item["pull_request"] = {"url": f"{repo_url}/pulls/{number}", "merged_at": iso(merged_at) if merged_at else None}
                item["comments"] = n_comments
                item["updated_at"] = iso(last)
                issues.append(item)

            # commits this week
            n_commits = poisson(rng, cfg["commits"]) if w not in cfg["quiet"] else 0
            for _ in range(n_commits):
                at = week_start + timedelta(seconds=rng.randrange(7 * 24 * 3600))
                if at >= SNAPSHOT:
                    continue
                if rng.random() < cfg["bot"]:
                    author = user("dependabot[bot]")
                elif rng.random() < 0.04:
                    author = None   # the commit email isn't linked to a GitHub account
                else:
                    author = user(rng.choices(maints, weights=cfg["weights"])[0])
                sha = "%040x" % rng.getrandbits(160)
                commits.append({
                    "sha": sha,
                    "url": f"{repo_url}/commits/{sha}",
                    "commit": {"author": {"date": iso(at)}},
                    "author": author,
                })

    # a page boundary moved while the fetch ran: one issue arrives twice, the second copy newer
    dup = next(i for i in issues if i["repository_url"].endswith("/chai-queue") and i["comments"] >= 2)
    older = json.loads(json.dumps(dup))
    older["comments"] = dup["comments"] - 1
    older["updated_at"] = iso(datetime.fromisoformat(dup["updated_at"].replace("Z", "+00:00")) - timedelta(hours=3))
    issues.append(older)

    scorecard = []
    scores = {"chai-queue": (7.4, "2026-12-14"), "kirana-ledger": (4.1, "2026-12-14"), "tiffin-api": (6.2, "2026-12-07"),
              "rangoli-charts": (6.8, "2026-12-14"), "mandi-parser": (5.5, "2026-11-30")}
    checks = ["Binary-Artifacts", "Branch-Protection", "Code-Review", "Dangerous-Workflow", "License", "Maintained",
              "Pinned-Dependencies", "Security-Policy", "Token-Permissions"]
    for name, (score, date) in scores.items():
        scorecard.append({
            "date": date,
            "repo": {"name": f"github.com/{ORG}/{name}"},
            "score": score,
            "checks": [{"name": c, "score": rng.choice([-1, 0, 3, 5, 8, 10])} for c in checks],
        })

    issues.sort(key=lambda i: (i["repository_url"], i["updated_at"]), reverse=True)
    comments.sort(key=lambda c: c["id"])
    commits.sort(key=lambda c: (c["url"].split("/commits/")[0], c["commit"]["author"]["date"]), reverse=True)
    for fname, obj in [("issues.json", issues), ("issue_comments.json", comments), ("commits.json", commits), ("scorecard.json", scorecard)]:
        (OUT / fname).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")
        print(fname, len(obj), (OUT / fname).stat().st_size, "bytes")


if __name__ == "__main__":
    main()
