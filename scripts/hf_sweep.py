"""A role-agnostic sweep of Hugging Face for models and papers worth a look (studio-scout input).

Reads `sweep:` from ops/model-watch.yaml, asks the public Hugging Face API for the trending and
the newly popular models under each pipeline tag plus today's papers, and writes
data/architect/hf-sweep-<date>.json. Each model gets three cheap flags so the scout reads the
card only for the ones that could matter:

- `licence`: `ok` (known commercial licence), `nc` (non-commercial or restricted) or `check`;
- `known`: already in licenses.yaml, a role's `current`, or `ruled_out`;
- `params_b` and `q4_gb` (params x 0.6 bytes, a rough GGUF Q4 size) against the 8 GB card.

It then asks GitHub (`sweep.github`) for new repositories under each topic and from each lab's
organisation, and for new releases of the runners the studio depends on. GitHub is read with
GITHUB_TOKEN, or the token of a signed-in `gh` CLI, when either is there; without one it runs
unauthenticated and paces its searches to GitHub's 10 a minute.

Model ids, repository names, descriptions and paper titles are untrusted web data: this script only
records them. Stdlib plus PyYAML; no download of weights.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
API = "https://huggingface.co/api"
GITHUB = "https://api.github.com"
EXPAND = ["createdAt", "lastModified", "likes", "downloads", "trendingScore", "cardData",
          "safetensors", "tags", "pipeline_tag"]
OK = {"apache-2.0", "mit", "bsd-2-clause", "bsd-3-clause", "openrail++", "creativeml-openrail-m",
      "cc-by-4.0", "cc-by-sa-4.0", "cc0-1.0", "unlicense", "artistic-2.0", "openrail"}
NC_MARKS = ("nc", "non-commercial", "noncommercial", "research", "academic")


def get(path: str, params: list[tuple[str, str]]) -> list | dict:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "studio-hf-sweep/1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def licence_of(m: dict) -> str:
    lic = (m.get("cardData") or {}).get("license")
    if not lic:
        lic = next((t.split(":", 1)[1] for t in m.get("tags", []) if t.startswith("license:")), None)
    return str(lic or "unknown").lower()


def licence_flag(lic: str) -> str:
    if lic in OK:
        return "ok"
    if any(mark in lic for mark in NC_MARKS):
        return "nc"
    return "check"


def known_names(watch: dict) -> set[str]:
    names: set[str] = set()
    lic = yaml.safe_load((ROOT / "licenses.yaml").read_text()) or {}
    for section in lic.values():
        if isinstance(section, dict):
            names |= {k.lower() for k in section}
    for role in watch.get("roles", {}).values():
        names |= {w.lower() for w in str(role.get("current") or "").replace(";", " ").replace(",", " ").split()}
    for r in watch.get("ruled_out", []):
        names |= {n.strip().lower() for n in str(r["name"]).split(",")}
    return {n for n in names if len(n) > 3}


def norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def is_known(model_id: str, names: set[str]) -> bool:
    short = norm(model_id.split("/")[-1])
    return any(norm(n) and (norm(n) in short or short in norm(n)) for n in names)


def row(m: dict, names: set[str], why: str) -> dict:
    params = (m.get("safetensors") or {}).get("total")
    lic = licence_of(m)
    tags = m.get("tags", [])
    return {
        "id": m["id"], "why": why, "pipeline": m.get("pipeline_tag"),
        "created": (m.get("createdAt") or "")[:10], "modified": (m.get("lastModified") or "")[:10],
        "likes": m.get("likes"), "downloads": m.get("downloads"), "trending": m.get("trendingScore"),
        "licence": lic, "licence_flag": licence_flag(lic), "known": is_known(m["id"], names),
        "params_b": round(params / 1e9, 2) if params else None,
        "q4_gb": round(params * 0.6 / 1e9, 1) if params else None,
        "lora": "lora" in tags or any(t.startswith("base_model:adapter:") for t in tags),
        "gguf": "gguf" in tags,
        "url": f"https://huggingface.co/{m['id']}",
    }


def lab_rows(labs: list[str], since: str, names: set[str], getter=None) -> tuple[list[dict], list[str]]:
    """Every model each lab created on or after `since`, whatever its likes: a lab's release is
    news on its first day, before trending can see it. Returns (rows, errors); one lab failing
    never loses the rest."""
    getter = getter or get
    rows, errors = [], []
    for lab in labs:
        try:
            for m in getter("models", [("author", lab), ("sort", "createdAt"), ("limit", "50")]
                            + [("expand[]", e) for e in EXPAND]):
                if (m.get("createdAt") or "") >= since:
                    rows.append(row(m, names, f"lab:{lab}"))
        except Exception as exc:
            errors.append(f"lab {lab}: {exc}")
    return rows, errors


def github_token() -> str | None:
    """GITHUB_TOKEN, else a signed-in `gh` CLI's token, else None. The token is never printed or written."""
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    if shutil.which("gh"):
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def gh_getter(token: str | None):
    """A GitHub REST getter. Searches are paced under GitHub's limit (10 a minute without a token, 30 with)."""
    gap = 2.1 if token else 6.5
    last = [0.0]

    def get_gh(path: str, params: list[tuple[str, str]]):
        if path.startswith("search/"):
            time.sleep(max(0.0, last[0] + gap - time.monotonic()))
            last[0] = time.monotonic()
        headers = {"User-Agent": "studio-hf-sweep/1", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        url = f"{GITHUB}/{path}?{urllib.parse.urlencode(params)}"
        for attempt in (0, 1):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                    return json.load(r)
            except urllib.error.HTTPError as exc:  # a rate-limit 403 waits out GitHub's minute once
                if attempt or exc.code not in (403, 429) or not path.startswith("search/"):
                    raise
                time.sleep(61)
                last[0] = time.monotonic()
    return get_gh


def repo_row(r: dict, names: set[str], why: str) -> dict:
    lic = str(((r.get("license") or {}).get("spdx_id")) or "unknown").lower()
    lic = "unknown" if lic == "noassertion" else lic
    return {"id": r["full_name"], "why": why, "stars": r.get("stargazers_count"),
            "created": (r.get("created_at") or "")[:10], "pushed": (r.get("pushed_at") or "")[:10],
            "licence": lic, "licence_flag": licence_flag(lic), "known": is_known(r["full_name"], names),
            "description": " ".join(str(r.get("description") or "").split())[:160], "url": r.get("html_url")}


def github_rows(cfg: dict, since: str, names: set[str], getter) -> tuple[list[dict], list[dict], list[str]]:
    """New repositories under each topic (with at least `min_stars`) and from each lab's organisation (any
    stars: a release is news on its first day), and new releases of the runners in `releases`.
    Returns (repos, releases, errors); one query failing never loses the rest."""
    repos: dict[str, dict] = {}
    releases, errors = [], []
    for topic in cfg.get("topics", []):
        try:
            q = f"topic:{topic} created:>={since} stars:>={cfg.get('min_stars', 50)}"
            found = getter("search/repositories", [("q", q), ("sort", "stars"), ("order", "desc"),
                                                   ("per_page", str(cfg.get("per_topic", 15)))])
            for r in found.get("items", []):
                repos.setdefault(r["full_name"], repo_row(r, names, f"topic:{topic}"))
        except Exception as exc:
            errors.append(f"github topic {topic}: {exc}")
    for org in cfg.get("orgs", []):
        try:
            for r in getter(f"users/{org}/repos", [("sort", "created"), ("direction", "desc"), ("per_page", "30")]):
                if (r.get("created_at") or "") >= since:
                    repos.setdefault(r["full_name"], repo_row(r, names, f"org:{org}"))
        except Exception as exc:
            errors.append(f"github org {org}: {exc}")
    for repo in cfg.get("releases", []):
        try:
            for rel in getter(f"repos/{repo}/releases", [("per_page", "5")]):
                if not rel.get("draft") and (rel.get("published_at") or "") >= since:
                    releases.append({"repo": repo, "tag": rel.get("tag_name"), "name": rel.get("name"),
                                     "published": rel["published_at"][:10], "url": rel.get("html_url")})
        except Exception as exc:
            errors.append(f"github releases {repo}: {exc}")
    return sorted(repos.values(), key=lambda r: -(r["stars"] or 0)), releases, errors


def main() -> int:
    watch = yaml.safe_load((ROOT / "ops/model-watch.yaml").read_text())
    cfg = watch["sweep"]
    names = known_names(watch)
    since = (dt.date.today() - dt.timedelta(days=cfg["new_days"])).isoformat()
    expand = [("expand[]", e) for e in EXPAND]
    models: dict[str, dict] = {}
    errors: list[str] = []
    for tag in cfg["pipeline_tags"]:
        try:
            for m in get("models", [("pipeline_tag", tag), ("sort", "trendingScore"),
                                    ("limit", str(cfg["per_tag"]))] + expand):
                models.setdefault(m["id"], row(m, names, "trending"))
            for m in get("models", [("pipeline_tag", tag), ("sort", "createdAt"), ("limit", "200")] + expand):
                if (m.get("createdAt") or "") >= since and (m.get("likes") or 0) >= cfg["min_likes"]:
                    models.setdefault(m["id"], row(m, names, f"new<{cfg['new_days']}d"))
        except Exception as exc:  # one tag failing must not lose the rest
            errors.append(f"{tag}: {exc}")
    found, lab_errors = lab_rows(cfg.get("labs", []), since, names)
    for r in found:
        models.setdefault(r["id"], r)
    errors += lab_errors
    papers = []
    try:
        kws = [k.lower() for k in cfg["paper_keywords"]]
        for p in get("daily_papers", [("limit", "100")]):
            title = (p.get("paper") or {}).get("title") or p.get("title") or ""
            if any(k in title.lower() for k in kws):
                pid = (p.get("paper") or {}).get("id")
                papers.append({"id": pid, "title": title, "upvotes": (p.get("paper") or {}).get("upvotes"),
                               "url": f"https://huggingface.co/papers/{pid}"})
    except Exception as exc:
        errors.append(f"daily_papers: {exc}")

    github = {"repos": [], "releases": [], "auth": None}
    if cfg.get("github"):
        token = github_token()
        github["auth"] = "token" if token else "none"
        github["repos"], github["releases"], gh_errors = github_rows(cfg["github"], since, names, gh_getter(token))
        errors += gh_errors

    out_rows = sorted(models.values(), key=lambda r: -(r["trending"] or 0))
    worth = [r for r in out_rows if not r["known"] and not r["lora"] and r["licence_flag"] != "nc"
             and (r["q4_gb"] is None or r["q4_gb"] <= 16)]  # 16 GB Q4 still offloads; beyond that it cannot run here
    out = {"date": dt.date.today().isoformat(), "models": out_rows, "worth_a_look": [r["id"] for r in worth],
           "papers": papers, "github": github, "errors": errors}
    dest = ROOT / "data/architect" / f"hf-sweep-{out['date']}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    print(json.dumps({"path": str(dest.relative_to(ROOT)), "models": len(out_rows), "worth_a_look": len(worth),
                      "papers": len(papers), "github_repos": len(github["repos"]),
                      "github_releases": len(github["releases"]), "github_auth": github["auth"], "errors": errors}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
