"""Single-writer discovery and metadata search. Only refresh uses GitHub."""

import argparse
import sys
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote_plus

from hunch_cli import discover, package as d
from hunch_cli.package import check, release, version


class NotFound(OSError):
    pass


def gh_get(path):
    try:
        result = subprocess.run(
            ["gh", "api", "--hostname", "github.com", "-X", "GET", "-i", path],
            capture_output=True,
            encoding="utf-8",
            timeout=20,
        )
        headers, separator, body = result.stdout.replace("\r\n", "\n").partition("\n\n")
        status = re.match(r"HTTP/\d+(?:\.\d+)? (\d{3})(?: |\n|$)", headers)
        if not separator or not status:
            raise OSError("Missing HTTP status")
        if status[1] == "404":
            raise NotFound(path)
        if result.returncode or status[1] != "200":
            raise OSError("API unavailable")
        return json.loads(body)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise OSError("API unavailable") from exc


def scan(get, state):
    errors = []
    complete = False
    try:
        ids, complete = candidates(get)
        for rid in sorted(ids | set(state)):
            base = f"repositories/{rid}"
            try:
                m = get(base)
            except NotFound:
                if rid in state:
                    state[rid]["active"] = []
                continue
            check(m["id"] == rid, "wrong ID")
            s = state.setdefault(rid, dict(owner=m["owner"]["id"], pins={}, active=[]))
            if (
                any(m[k] for k in ("private", "archived", "fork", "disabled"))
                or d.TOPIC not in m["topics"]
                or s["owner"] != m["owner"]["id"]
            ):
                s["active"] = []
                continue
            tags = get(base + "/tags?per_page=100")
            active = []
            if len(tags) >= 100:
                s["active"] = []
                errors.append([rid, "*", "100-tag limit; repository suspended"])
                continue
            for row in tags:
                tag = row["name"]
                if not version.fullmatch(tag):
                    continue
                try:
                    pin, _ = release(get, m, tag, s["pins"].get(tag), discovery=True)
                    for old in s["pins"].values():
                        check(
                            old["recipe"] != pin["recipe"]
                            or old["artifact"] == pin["artifact"],
                            "revision changed",
                        )
                    s["pins"][tag] = pin
                    active.append(m["full_name"].lower() + "@" + tag)
                except (ValueError, TypeError, RecursionError) as e:
                    errors.append([rid, tag, type(e).__name__])
            s["active"] = active
    except OSError:
        complete = False
        errors.append("deferred")
    return dict(
        complete=complete,
        listed=sorted(x for s in state.values() for x in s["active"]),
        errors=errors,
    )


def candidates(get, query="topic:hunch-playbook fork:true is:public"):
    ids = set()
    for page in range(1, 11):
        data = get(
            f"search/repositories?q={quote_plus(query)}&per_page=100&page={page}"
        )
        ids.update(row["id"] for row in data["items"])
        if data["incomplete_results"]:
            return ids, False
        if len(data["items"]) < 100 or len(ids) >= data["total_count"]:
            return ids, len(ids) == data["total_count"]
    return ids, False


def refresh(get, previous):
    state = {int(k): dict(v, pins=v["pins"].copy()) for k, v in previous.items()}
    report = scan(get, state)
    check(report["complete"], "scan incomplete; retained prior index")
    check(len(report["listed"]) == len(set(report["listed"])), "ambiguous address")
    for rid, tag, reason in report["errors"]:
        print(f"Excluded {rid}@{tag}: {reason}", file=sys.stderr)
    return {str(k): v for k, v in state.items()}


def search(state, query):
    matches = []
    for rid, repo in state.items():
        for address in repo["active"]:
            tag = address.split("@")[1]
            pin = repo["pins"][tag]
            row = dict(address=address, repo_id=rid, owner_id=repo["owner"], **pin)
            if discover.matches(row, query):
                matches.append(row)

    def order(row):
        repo, tag = row["address"].split("@v")
        return repo, tuple(-int(x) for x in tag.split("."))

    return sorted(matches, key=order)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, default=Path("index.json"))
    commands = p.add_subparsers(dest="action", required=True)
    commands.add_parser("refresh")
    commands.add_parser("search").add_argument("query", nargs="?", default="")
    args = p.parse_args()
    path = args.state
    try:
        state = json.loads(path.read_bytes()) if path.exists() else {}
        if args.action == "refresh":
            state = refresh(gh_get, state)
            with NamedTemporaryFile(dir=path.parent, delete=False) as f:
                tmp = Path(f.name)
            try:
                tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
                os.replace(tmp, path)
            finally:
                tmp.unlink(missing_ok=True)
        print(
            json.dumps(
                search(state, getattr(args, "query", "")), indent=2, sort_keys=True
            )
        )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
