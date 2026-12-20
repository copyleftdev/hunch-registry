import json
import unittest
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

    def test_reject_unsafe_command(self):
        self.repo["active"] = ["a/b;echo@v1.0.0"]
        with self.assertRaises(ValueError):
            catalog.public(self.previous)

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
