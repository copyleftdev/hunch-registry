"""Export the active public projection, never the local index."""

import hashlib
import json
import re
import shutil
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import index
from hunch_cli.package import check, validate_discovery

REVIEWED = json.loads(Path("reviewed.json").read_bytes())
FIELDS = ("recipe", "artifact", "commit", "target", "source")
SLUG = r"[a-z0-9][a-z0-9._-]{0,63}"


def policy(row):
    text = row["policy_text"]
    check(
        hashlib.sha256(text.encode()).hexdigest() == row["source"]["policy.json"],
        "policy hash mismatch",
    )
    return json.loads(text)


def seed(previous):
    state = deepcopy(previous)
    for row in REVIEWED:
        repo = state.setdefault(
            row["repo_id"], dict(owner=row["owner_id"], active=[], pins={})
        )
        tag = row["address"].split("@")[1]
        pin = {k: row[k] for k in FIELDS}
        check(
            repo["owner"] == row["owner_id"]
            and repo["pins"].setdefault(tag, pin) == pin,
            "pin conflict",
        )
    return state


def public(state):
    rows = []
    for item in index.search(state, ""):
        check(
            re.fullmatch(rf"{SLUG}/{SLUG}@v[0-9]+\.[0-9]+\.[0-9]+", item["address"]),
            "unsafe address",
        )
        check(re.fullmatch(rf"{SLUG}@{SLUG}", item["recipe"]), "unsafe recipe")
        for key, size in [("artifact", 64), ("commit", 40), ("target", 40)]:
            check(re.fullmatch("[0-9a-f]{%d}" % size, item[key]), "invalid digest")
        row = {
            k: item[k]
            for k in (
                "address",
                "recipe",
                "artifact",
                "commit",
                "target",
                "repo_id",
                "owner_id",
            )
        }
        if "discovery" in item:
            validate_discovery(item["discovery"], item.get("demo"))
            row["discovery"] = {
                k: item["discovery"][k]
                for k in ("description", "category", "keywords", "examples")
            }
        for reviewed in REVIEWED:
            if item.items() <= reviewed.items():
                row["policy"] = policy(reviewed)
        rows.append(row)
    return rows


def main():
    cache = Path("active-pins.json")
    previous = json.loads(cache.read_bytes()) if cache.exists() else {}
    state = index.refresh(index.gh_get, seed(previous))
    rows = public(state)
    # Retain accepted pins even while a release is hidden. Never cache listings.
    pins = {
        rid: dict(owner=repo["owner"], pins=repo["pins"], active=[])
        for rid, repo in state.items()
        if repo["pins"]
    }
    out = Path("_site")
    out.mkdir()
    for name in ("index.html", "app.js", "style.css", "mark.svg", "icon.svg"):
        shutil.copyfile(Path("web") / name, out / name)
    payload = dict(
        updated=datetime.now(timezone.utc).isoformat(timespec="seconds"), releases=rows
    )
    (out / "catalog.json").write_text(json.dumps(payload, sort_keys=True))
    pending = cache.with_suffix(".tmp")
    pending.write_text(json.dumps(pins, sort_keys=True))
    pending.replace(cache)
    print(f"{len(rows)} active releases")


if __name__ == "__main__":
    main()
