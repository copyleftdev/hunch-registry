import json
import subprocess
import unittest
from unittest.mock import patch

import index


def response(status, data):
    output = (
        f"HTTP/2.0 {status}\r\nContent-Type: application/json\r\n\r\n{json.dumps(data)}"
    )
    return subprocess.CompletedProcess([], int(status != 200), output, "")


class Tests(unittest.TestCase):
    def setUp(self):
        self.old = {
            "42": dict(
                owner=1, pins={"v1.0.0": {"target": "abc"}}, active=["a/b@v1.0.0"]
            )
        }
        self.discovery = response(
            200, dict(incomplete_results=False, total_count=1, items=[{"id": 43}])
        )
        self.repo = response(
            200,
            dict(
                id=43,
                owner={"id": 2},
                private=False,
                archived=False,
                disabled=False,
                fork=False,
                topics=[index.d.TOPIC],
            ),
        )

    @patch("subprocess.run")
    def test_missing_history_keeps_pins_and_continues(self, run):
        run.side_effect = [
            self.discovery,
            response(404, {}),
            self.repo,
            response(200, []),
        ]
        updated = index.refresh(index.gh_get, self.old)
        self.assertEqual(updated["42"], dict(self.old["42"], active=[]))
        self.assertEqual(updated["43"]["owner"], 2)
        self.assertTrue(self.old["42"]["active"])

    @patch("subprocess.run")
    def test_api_failures_discard_partial_refresh(self, run):
        before = json.dumps(self.old)
        for failure in (
            response(403, {}),
            response(429, {}),
            response(503, {"message": "404"}),
            subprocess.CompletedProcess([], 1, "", "gh: HTTP 404"),
            subprocess.TimeoutExpired("gh", 20),
        ):
            with self.subTest(failure=failure):
                run.side_effect = [self.discovery, response(404, {}), failure]
                with self.assertRaisesRegex(ValueError, "scan incomplete"):
                    index.refresh(index.gh_get, self.old)
                self.assertEqual(json.dumps(self.old), before)

    @patch("subprocess.run")
    def test_tags_404_is_not_a_missing_repository(self, run):
        run.side_effect = [self.discovery, self.repo, response(404, {})]
        with self.assertRaisesRegex(ValueError, "scan incomplete"):
            index.refresh(index.gh_get, {})

    def test_large_repository_isolated(self):
        def get(path):
            if path.startswith("search"):
                return dict(incomplete_results=False, total_count=1, items=[{"id": 43}])
            rid = int(path.split("/")[1])
            if "/tags?" in path:
                return [{"name": "v1.0.0"}] * (100 if rid == 42 else 1)
            return dict(
                id=rid,
                owner={"id": rid - 41},
                private=False,
                archived=False,
                disabled=False,
                fork=False,
                topics=[index.d.TOPIC],
                full_name="new/route",
            )

        with patch(
            "index.release", return_value=({"recipe": "route@1"}, None)
        ) as release:
            result = index.refresh(get, self.old)
        release.assert_called_once_with(
            get, get("repositories/43"), "v1.0.0", None, discovery=True
        )
        self.assertEqual(result["42"], dict(self.old["42"], active=[]))
        self.assertEqual(result["43"]["active"], ["new/route@v1.0.0"])

    def test_partial(self):
        old = {"42": {"owner": 1, "pins": {}, "active": ["alice/route@v1.0.0"]}}

        def interrupted(path):
            raise OSError("throttled")

        with self.assertRaises(ValueError):
            index.refresh(interrupted, old)
        self.assertTrue(old["42"]["active"])

    def test_newest_matching(self):
        tags = ["v1.0.0", "v1.2.0", "v1.10.0"]
        repo = dict(
            owner=1,
            active=["org/r@" + t for t in tags],
            pins={t: dict(recipe="r@1") for t in tags},
        )
        self.assertEqual(
            [x["address"] for x in index.search({"2": repo}, "r")],
            ["org/r@" + t for t in reversed(tags)],
        )

    def test_two_publishers(self):
        state = {
            str(i): dict(
                active=[f"{name}/route@v1.0.0"],
                owner=i,
                pins={"v1.0.0": dict(recipe="support-route@1")},
            )
            for i, name in enumerate(["alice", "bob"], 1)
        }
        self.assertEqual(len(index.search(state, "support-route")), 2)
        self.assertEqual(len(index.search(state, "bob/")), 1)

    def test_keyword_search(self):
        pin = dict(
            recipe="route@1",
            discovery=dict(
                description="Route tickets",
                category="support",
                keywords=["triage"],
                examples=0,
            ),
        )
        state = {"42": dict(owner=1, active=["a/b@v1.0.0"], pins={"v1.0.0": pin})}
        self.assertEqual(index.search(state, "triage")[0]["address"], "a/b@v1.0.0")

    def test_optout(self):
        old = {"42": dict(owner=1, pins={}, active=["alice/route@v1.0.0"])}

        def get(path):
            if path.startswith("search"):
                return dict(incomplete_results=False, total_count=0, items=[])
            return dict(
                id=42,
                owner={"id": 1},
                private=False,
                archived=False,
                disabled=False,
                fork=False,
                topics=[],
            )

        self.assertFalse(index.search(index.refresh(get, old), ""))
