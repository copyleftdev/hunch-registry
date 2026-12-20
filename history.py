"""Resolve the hosted pin cache from Pages, never a mutable run conclusion."""

import json
import os
import re
import sys
from pathlib import Path

import catalog
from hunch_cli.package import check, validate_discovery, version
from index import gh_get


def positive(value):
    return type(value) is int and value > 0


def matches(record, **expected):
    for key, value in expected.items():
        actual = record.get(key)
        check(type(actual) is type(value) and actual == value, f"unexpected {key}")


def previous_key(repo, get):
    base = f"repos/{repo}"
    deployments = get(f"{base}/deployments?environment=github-pages&per_page=100")
    check(isinstance(deployments, list) and deployments, "missing Pages history")
    ids = [row.get("id") for row in deployments]
    check(
        all(map(positive, ids)) and ids == sorted(set(ids), reverse=True),
        "ambiguous deployment order",
    )
    for deployment in deployments:
        matches(deployment, environment="github-pages", ref="main")
        did = deployment["id"]
        statuses = get(f"{base}/deployments/{did}/statuses?per_page=100")
        # Never skip a possible success hidden by a later status or truncation.
        check(
            isinstance(statuses, list) and 0 < len(statuses) < 100,
            "incomplete deployment statuses",
        )
        latest = statuses[0]
        url = latest.get("log_url")
        prefix = re.escape(f"https://github.com/{repo}/actions/runs/")
        match = isinstance(url, str) and re.fullmatch(
            prefix + r"([1-9][0-9]*)/job/([1-9][0-9]*)", url
        )
        if not match:
            raise ValueError("invalid deployment job URL")
        for status in statuses[1:]:
            matches(status, log_url=url)
            check(
                status.get("state") in ("waiting", "queued", "pending", "in_progress"),
                "ambiguous deployment statuses",
            )
        if latest.get("state") in ("failure", "error"):
            continue
        matches(latest, state="success")
        run, job = map(int, match.groups())
        sha = deployment.get("sha")
        check(isinstance(sha, str) and re.fullmatch("[a-f0-9]{40}", sha), "invalid SHA")
        # Only attempt one necessarily built its own artifact. A partial retry
        # could have reused a different attempt's build; never guess its key.
        matches(
            get(f"{base}/actions/jobs/{job}"),
            id=job,
            run_id=run,
            html_url=url,
            name="deploy",
            status="completed",
            conclusion="success",
            head_branch="main",
            head_sha=sha,
            run_attempt=1,
        )
        matches(
            get(f"{base}/actions/runs/{run}/attempts/1"),
            id=run,
            run_attempt=1,
            head_branch="main",
            head_sha=sha,
            path=".github/workflows/pages.yml",
        )
        return f"active-v1-{run}-1"
    raise ValueError("no successful Pages deployment in lookup window")


def unique(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), "duplicate pin history key")
    return result


def validate(raw):
    state = json.loads(raw, object_pairs_hook=unique)
    check(isinstance(state, dict) and state, "empty pin history")
    for rid, repo in state.items():
        check(
            re.fullmatch("[1-9][0-9]*", rid)
            and isinstance(repo, dict)
            and positive(repo.get("owner"))
            and repo.get("active") == []
            and isinstance(repo.get("pins"), dict)
            and repo["pins"],
            "invalid repository",
        )
        for tag, pin in repo["pins"].items():
            check(
                version.fullmatch(tag)
                and isinstance(pin, dict)
                and set(pin) - {"discovery", "demo"} == set(catalog.FIELDS),
                "invalid pin",
            )
            if "demo" in pin:
                check("discovery" in pin and pin["demo"] is not None, "invalid demo")
            if "discovery" in pin:
                validate_discovery(pin["discovery"], pin.get("demo"))
            check(
                re.fullmatch(rf"{catalog.SLUG}@{catalog.SLUG}", pin["recipe"]),
                "invalid recipe",
            )
            for field in ("target", "commit"):
                check(re.fullmatch("[a-f0-9]{40}", pin[field]), "invalid git id")
            source = pin["source"]
            check(isinstance(source, dict) and source, "invalid source")
            for digest in (pin["artifact"], *source.values()):
                check(re.fullmatch("[a-f0-9]{64}", digest), "invalid digest")


if __name__ == "__main__":
    if sys.argv[1:] == ["key"]:
        print(previous_key(os.environ["GITHUB_REPOSITORY"], gh_get))
    elif sys.argv[1:] == ["validate"]:
        validate(Path("active-pins.json").read_bytes())
    else:
        raise SystemExit("usage: history.py key|validate")
