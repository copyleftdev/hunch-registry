import json
import unittest
from pathlib import Path

import catalog


class Workflow(unittest.TestCase):
    def test_no_reruns_or_mutable_run_lookup(self):
        workflow = Path(".github/workflows/pages.yml").read_text()
        build, deploy = workflow.split("\n  deploy:\n")
        for job in (build, deploy):
            self.assertIn("github.run_attempt == '1'", job.split("steps:")[0])
        self.assertNotIn("status=success", workflow)
        self.assertIn("python history.py key", build)
        self.assertIn("python history.py validate", build)
        self.assertIn('test "$EXACT_HISTORY" = true', build)


class History(unittest.TestCase):
    def setUp(self):
        import history

        self.history = history
        self.url = "https://github.com/a/b/actions/runs/10/job/20"
        self.pages = "repos/a/b/deployments?environment=github-pages&per_page=100"
        self.status = "repos/a/b/deployments/8/statuses?per_page=100"
        self.deployment = dict(
            id=8, environment="github-pages", ref="main", sha="a" * 40
        )
        self.success = dict(state="success", log_url=self.url)
        self.job = dict(
            id=20,
            run_id=10,
            name="deploy",
            run_attempt=1,
            head_branch="main",
            head_sha="a" * 40,
            html_url=self.url,
            status="completed",
            conclusion="success",
        )
        self.api = {
            self.pages: [self.deployment, dict(self.deployment, id=7)],
            self.status: [self.success, dict(state="waiting", log_url=self.url)],
            "repos/a/b/actions/jobs/20": self.job,
            "repos/a/b/actions/runs/10/attempts/1": dict(
                id=10,
                run_attempt=1,
                path=".github/workflows/pages.yml",
                head_branch="main",
                head_sha="a" * 40,
            ),
        }

    def key(self):
        # No mutable run summary: a failed or running retry hides run 10 there.
        return self.history.previous_key("a/b", self.api.__getitem__)

    def test_deployed_job_survives_changed_run_conclusion(self):
        self.assertEqual(self.key(), "active-v1-10-1")

    def test_failed_deployment_does_not_advance_history(self):
        self.api[self.pages].insert(0, dict(self.deployment, id=9))
        self.api[self.status.replace("/8/", "/9/")] = [
            dict(self.success, state="failure")
        ]
        self.assertEqual(self.key(), "active-v1-10-1")

    def test_deploy_only_retry_or_mismatched_job_cannot_select_cache(self):
        for change in (
            dict(run_attempt=2),
            dict(run_attempt=True),
            dict(run_id=11),
            dict(head_branch="other"),
            dict(name="build"),
            dict(conclusion=None),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.api["repos/a/b/actions/jobs/20"] = dict(self.job, **change)
                self.key()

    def test_never_fall_back_past_uncertain_state(self):
        for rows in (
            [],
            [self.success] * 2,
            [dict(self.success, log_url=self.url + "?x")],
            [dict(self.success, state="in_progress")],
            [dict(state="inactive")],
            [dict(self.success, state="failure"), self.success],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.api[self.status] = rows
                self.key()

    def test_discovery_pin_history(self):
        data = catalog.seed({})
        pins = next(iter(data.values()))["pins"]
        tag, original = next(iter(pins.items()))
        info = dict(
            description="Route tickets",
            category="support",
            keywords=["triage"],
            examples=0,
        )
        demo = "a" * 64
        pins[tag] = dict(original, discovery=info)
        self.history.validate(json.dumps(data))
        pins[tag] = dict(original, discovery=dict(info, examples=1), demo=demo)
        self.history.validate(json.dumps(data))
        for extra in (
            dict(demo=demo),
            dict(discovery=info, demo=None),
            dict(discovery=info, demo=demo),
            dict(discovery=dict(info, examples=1)),
            dict(discovery=dict(info, examples=1), demo="bad"),
            dict(discovery=dict(info, examples=9), demo=demo),
            dict(discovery=info, unknown=True),
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                pins[tag] = dict(original, **extra)
                self.history.validate(json.dumps(data))

    def test_cache_cannot_silently_reset_or_alias_ids(self):
        data = catalog.seed({})
        self.history.validate(json.dumps(data))
        for raw in (
            "{}",
            "null",
            '{"1":{},"1":{}}',
            json.dumps({"01": next(iter(data.values()))}),
            '{"1":{"owner":1,"pins":{"v1.0.0":null},"active":[]}}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.history.validate(raw)
