import json
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from contextlib import chdir
import shutil
from pathlib import Path
import catalog


class Catalog(unittest.TestCase):
    def setUp(self):
        self.previous = catalog.seed({})
        self.repo = self.previous["1504623936"]
        self.repo["active"] = ["copyleftdev/hunch-support-route@v1.0.0"]

    def test_active_only(self):
        self.repo["internal"] = "private"
        rows = catalog.public(self.previous)
        self.assertEqual(len(rows), 1)
        self.assertNotIn("private", json.dumps(rows))
        self.assertNotIn("v1.1.0", json.dumps(rows))
        self.assertEqual(rows[0]["policy"][0][1][2], 0.925)
        self.repo["active"].clear()
        self.assertEqual(catalog.public(self.previous), [])

    def test_no_unreviewed_policy(self):
        rows = catalog.public({"2": self.repo})
        self.assertNotIn("policy", rows[0])
        self.assertNotIn("source", rows[0])
        self.assertNotIn("policy", json.dumps(rows))

    def test_public_discovery_does_not_grant_review(self):
        fields = dict(
            description="Route tickets", category="support", keywords=["triage"]
        )
        pin = self.repo["pins"]["v1.0.0"]
        pin.update(discovery=dict(fields, examples=1), demo="a" * 64)
        (row,) = catalog.public(self.previous)
        self.assertEqual(row["discovery"], dict(fields, examples=1))
        self.assertNotIn("examples", row)
        self.assertNotIn("demo", row)
        self.assertNotIn("policy", row)
        self.assertNotIn("source", row)

    def test_reject_example_contents_in_public_metadata(self):
        self.repo["pins"]["v1.0.0"]["discovery"] = dict(
            description="Route tickets",
            category="support",
            keywords=["triage"],
            examples=[{"input": "private"}],
        )
        with self.assertRaises(ValueError):
            catalog.public(self.previous)

    def test_reject_unsafe_command(self):
        self.repo["active"] = ["a/b;echo@v1.0.0"]
        with self.assertRaises(ValueError):
            catalog.public(self.previous)

    def test_moved_tag_stays_hidden_across_builds(self):
        tag = "v1.0.0"
        original = self.repo["pins"][tag]
        target = "a" * 40

        def get(path):
            if path.startswith("search"):
                return dict(incomplete_results=False, total_count=1, items=[{"id": 2}])
            if path == "repositories/2":
                return dict(
                    id=2,
                    owner={"id": self.repo["owner"]},
                    private=False,
                    archived=False,
                    disabled=False,
                    fork=False,
                    topics=[catalog.index.d.TOPIC],
                    full_name="a/b",
                )
            if "/tags?" in path:
                return [{"name": tag}]
            if "/ref/" in path:
                return {"object": dict(type="commit", sha=target)}
            self.fail("unexpected download: " + path)

        web = Path("web").resolve()
        with (
            TemporaryDirectory() as tmp,
            chdir(tmp),
            patch.object(catalog, "REVIEWED", []),
            patch.object(catalog.index, "gh_get", get),
        ):
            Path("web").symlink_to(web)
            cache = Path("active-pins.json")
            cache.write_text(
                json.dumps(
                    {
                        "2": dict(
                            owner=self.repo["owner"], pins={tag: original}, active=[]
                        )
                    }
                )
            )
            for expected in [[], [], ["a/b@v1.0.0"]]:
                if expected:
                    target = original["target"]
                catalog.main()
                rows = json.loads(Path("_site/catalog.json").read_text())["releases"]
                self.assertEqual([r["address"] for r in rows], expected)
                self.assertEqual(
                    json.loads(cache.read_text())["2"]["pins"][tag], original
                )
                shutil.rmtree("_site")

    def test_pin_conflict(self):
        self.repo["pins"]["v1.0.0"]["target"] = "a" * 40
        with self.assertRaises(ValueError):
            catalog.seed(self.previous)

    def test_approved_policy_bytes(self):
        for row in json.loads(Path("reviewed.json").read_bytes()):
            self.assertEqual(catalog.policy(row), json.loads(row["policy_text"]))
            row["policy_text"] += " "
            with self.assertRaises(ValueError):
                catalog.policy(row)
