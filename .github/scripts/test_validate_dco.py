# SPDX-License-Identifier: GPL-3.0-only
"""Regression tests for the trusted DCO validator."""

from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

import validate_dco as gate
from validate_dco import signed_off


class DcoTests(unittest.TestCase):
    def setUp(self):
        bot = {"id": 49699333, "login": "dependabot[bot]", "type": "Bot"}
        sha = "a" * 40
        self.entry = {
            "sha": sha,
            "author": bot.copy(),
            "commit": {
                "author": {
                    "name": "dependabot[bot]",
                    "email": "49699333+dependabot[bot]@users.noreply.github.com",
                },
                "verification": {"verified": True, "reason": "valid"},
                "message": "Update dependency\n\nSigned-off-by: dependabot[bot] <support@github.com>",
            },
        }
        self.pull = {
            "user": bot.copy(), "head": {"repo": {"id": 1}}, "base": {"repo": {"id": 1}},
        }
        self.commit = {
            "oid": sha,
            "signature": {
                "isValid": True, "state": "VALID", "wasSignedByGitHub": True,
                "signer": {"databaseId": 19864447},
            },
        }

    def check_signoff(self):
        return signed_off(self.entry, self.pull, "owner/repo")

    def github_response(self):
        return {"data": {"repository": {"object": self.commit}}}

    def test_authenticated_dependabot_signoff(self):
        with patch("validate_dco.api", return_value=self.github_response()) as api:
            self.assertTrue(self.check_signoff())
        path, body = api.call_args.args
        self.assertEqual(path, "/graphql")
        self.assertEqual(body["variables"], {"owner": "owner", "name": "repo", "oid": self.entry["sha"]})

    def test_rejects_spoofed_author_or_pr_metadata_before_graphql(self):
        for label, record, field, value in (
            ("other account", self.entry, "author", {"id": 1, "login": "dependabot[bot]", "type": "Bot"}),
            ("human PR", self.pull, "user", {"id": 1, "login": "human", "type": "User"}),
            ("fork PR", self.pull, "head", {"repo": {"id": 2}}),
            ("unsigned copy", self.entry["commit"], "verification", {"verified": False, "reason": "unsigned"}),
        ):
            with self.subTest(label=label), patch.dict(record, {field: value}):
                with patch("validate_dco.api") as api:
                    self.assertFalse(self.check_signoff())
                    api.assert_not_called()

    def test_rejects_signature_without_github_attestation(self):
        for field, value in (
            ("isValid", False), ("state", "INVALID"), ("wasSignedByGitHub", False),
            ("signer", {"databaseId": 123}), ("signer", None),
        ):
            with self.subTest(field=field, value=value):
                record = deepcopy(self.commit)
                record["signature"][field] = value
                response = {"data": {"repository": {"object": record}}}
                with patch("validate_dco.api", return_value=response):
                    self.assertFalse(self.check_signoff())

    def test_rejects_signature_for_another_commit(self):
        self.commit["oid"] = "b" * 40
        with patch("validate_dco.api", return_value=self.github_response()):
            self.assertFalse(self.check_signoff())

    def test_alias_does_not_replace_coauthor_signoff(self):
        self.entry["commit"]["message"] += "\nCo-authored-by: Contributor <contributor@example.com>"
        with patch("validate_dco.api") as api:
            self.assertFalse(self.check_signoff())
            api.assert_not_called()

    def test_humans_and_other_bots_need_exact_signoff(self):
        for name in ("Contributor", "other[bot]"):
            with self.subTest(name=name), patch("validate_dco.api") as api:
                self.entry["commit"]["author"] = {"name": name, "email": "author@example.com"}
                self.assertFalse(self.check_signoff())
                self.entry["commit"]["message"] = f"Change\n\nSigned-off-by: {name} <author@example.com>"
                self.assertTrue(self.check_signoff())
                api.assert_not_called()


class OwnerAiTests(unittest.TestCase):
    def setUp(self):
        self.owner = {"id": 88285535, "login": "hugo2006alm", "type": "User"}
        self.web_flow = {"id": 19864447, "login": "web-flow", "type": "User"}
        self.repo = {
            "id": 1479511903, "full_name": "hugo2006alm/continuum",
            "owner": self.owner.copy(), "fork": False,
        }
        self.head, self.tip, self.tree = "a" * 40, "b" * 40, "d" * 40
        self.path = "/repos/hugo2006alm/continuum/pulls/23"
        self.ref_path = "/repos/hugo2006alm/continuum/git/ref/heads/main"
        self.files_path = f"/repos/{gate.OWNER_REPO}/commits/{self.head}?per_page=100&page=1"
        self.entry = {
            "sha": self.head, "author": self.owner.copy(),
            "committer": self.web_flow.copy(), "parents": [{"sha": self.tip}],
            "commit": {
                "author": {"name": "Fixture", "email": "fixture@example.com"},
                "tree": {"sha": self.tree},
                "verification": {"verified": True, "reason": "valid"},
                "message": (
                    "docs: synthetic example\n\n"
                    "AI-Contribution: continuum-owner-ai-v1\n"
                    "AI-Assisted-By: Codex\nAI-Provenance: reviewed"
                ),
            },
        }
        self.pull = {
            "number": 23, "user": self.owner.copy(), "commits": 1, "changed_files": 1,
            "head": {"repo": deepcopy(self.repo), "sha": self.head, "ref": "ai/example"},
            "base": {"repo": deepcopy(self.repo), "sha": self.tip, "ref": "main"},
        }
        self.event = {
            "number": 23, "action": "synchronize",
            "sender": self.owner.copy(), "repository": deepcopy(self.repo),
            "pull_request": deepcopy(self.pull),
        }
        self.files = [{"filename": "docs/research/example.md", "status": "modified"}]
        self.object = {
            "oid": self.head,
            "signature": {
                "isValid": True, "state": "VALID", "wasSignedByGitHub": True,
                "signer": {"databaseId": 19864447},
            },
        }
        self.tips = [self.tip, self.tip]
        self.exact = {"sha": self.head, "parents": [{"sha": self.tip}],
                      "commit": {"tree": {"sha": self.tree}}}

    def mock_api(self, path, payload=None):
        if path == self.ref_path:
            return {"ref": "refs/heads/main",
                    "object": {"type": "commit", "sha": self.tips.pop(0)}}
        if path == "/graphql":
            self.assertEqual(payload["variables"], {
                "owner": "hugo2006alm", "name": "continuum", "oid": self.head,
            })
            return {"data": {"repository": {"object": deepcopy(self.object)}}}
        if path == self.files_path:
            return deepcopy(self.exact) | {"files": deepcopy(self.files)}
        self.fail(f"Unexpected read-only API call: {path}")

    def check_ai(self, repository=gate.OWNER_REPO, trailers=None):
        if trailers is None:
            trailers = gate.parsed_trailers(self.entry["commit"])
        with patch("validate_dco.api", side_effect=self.mock_api):
            return gate.owner_ai_contribution(
                self.entry, self.pull, repository, self.event, self.path, trailers
            )

    def test_owner_authenticated_ai_route_is_not_dco(self):
        self.assertTrue(self.check_ai())
        self.assertFalse(signed_off(self.entry, self.pull, gate.OWNER_REPO))

    def test_declared_ai_route_needs_exact_markers_and_no_human_trailers(self):
        correct = gate.parsed_trailers(self.entry["commit"])
        variants = [
            {"ai-contribution": ["other"]},
            {"ai-contribution": ["continuum-owner-ai-v1", "continuum-owner-ai-v1"]},
            {"ai-assisted-by": ["unknown"]},
            {"ai-provenance": ["unreviewed"]},
            {"signed-off-by": ["Fixture <fixture@example.com>"]},
            {"co-authored-by": ["Other <other@example.com>"]},
        ]
        for change in variants:
            with self.subTest(change=change):
                values = correct | change
                with patch("validate_dco.api") as api:
                    self.assertFalse(gate.owner_ai_contribution(
                        self.entry, self.pull, gate.OWNER_REPO, self.event, self.path, values
                    ))
                    self.assertFalse(signed_off(self.entry, self.pull, gate.OWNER_REPO, values))
                    api.assert_not_called()
        for key in correct:
            with self.subTest(missing=key):
                trailers = {k: v for k, v in correct.items() if k != key}
                with patch("validate_dco.api") as api:
                    self.assertFalse(gate.owner_ai_contribution(
                        self.entry, self.pull, gate.OWNER_REPO, self.event, self.path, trailers
                    ))
                    api.assert_not_called()

    def test_human_must_use_real_dco_and_can_disclose_ai(self):
        self.entry["commit"]["message"] = (
            "Human work\n\nAI-Assisted-By: Codex\nSigned-off-by: Fixture <fixture@example.com>"
        )
        self.assertTrue(signed_off(self.entry, self.pull, gate.OWNER_REPO))
        self.entry["commit"]["message"] += "\nCo-authored-by: Other <other@example.com>"
        self.assertFalse(signed_off(self.entry, self.pull, gate.OWNER_REPO))
        self.entry["commit"]["message"] += "\nSigned-off-by: Other <other@example.com>"
        self.assertTrue(signed_off(self.entry, self.pull, gate.OWNER_REPO))

    def test_rejects_spoofed_identity_and_repository_metadata(self):
        bogus = self.owner | {"id": 1}
        for label, record, field, value in (
            ("sender", self.event, "sender", bogus),
            ("PR creator", self.pull, "user", bogus),
            ("commit author", self.entry, "author", bogus),
            ("committer", self.entry, "committer", self.web_flow | {"id": 1}),
            ("webhook repo", self.event, "repository", self.repo | {"id": 2}),
            ("fork head", self.pull["head"], "repo", self.repo | {"fork": True}),
            ("other head repo", self.pull["head"], "repo", self.repo | {"id": 2}),
            ("wrong repo owner", self.pull["base"], "repo", self.repo | {"owner": bogus}),
            ("head ref", self.pull["head"], "ref", "unscoped/example"),
            ("base ref", self.pull["base"], "ref", "other"),
            ("event action", self.event, "action", "unknown"),
            ("other PR", self.event, "number", 24),
            ("wrong head", self.event["pull_request"]["head"], "sha", "c" * 40),
            ("history", self.pull, "commits", 2),
            ("merge commit", self.entry, "parents", [{"sha": self.tip}, {"sha": "c" * 40}]),
            ("no parent", self.entry, "parents", []),
            ("too many files", self.pull, "changed_files", 100),
            ("no changes", self.pull, "changed_files", 0),
        ):
            with self.subTest(label=label), patch.dict(record, {field: value}):
                with patch("validate_dco.api") as api:
                    self.assertFalse(gate.owner_ai_contribution(
                        self.entry, self.pull, gate.OWNER_REPO, self.event, self.path,
                        gate.parsed_trailers(self.entry["commit"])
                    ))
                    api.assert_not_called()

    def test_other_repository_rejected(self):
        with patch("validate_dco.api") as api:
            self.assertFalse(gate.owner_ai_contribution(
                self.entry, self.pull, "another/continuum", self.event, self.path,
                gate.parsed_trailers(self.entry["commit"])
            ))
            api.assert_not_called()

    def test_stale_base_or_moved_base_never_pass(self):
        self.tips = ["c" * 40]
        self.assertFalse(self.check_ai())
        self.tips = [self.tip, "c" * 40]
        self.assertFalse(self.check_ai())

    def test_requires_exact_signature_and_github_web_flow(self):
        for key, value in (
            ("isValid", False), ("state", "INVALID"), ("wasSignedByGitHub", False),
            ("signer", {"databaseId": 1}), ("signer", None),
        ):
            with self.subTest(key=key), patch.dict(self.object["signature"], {key: value}):
                self.tips = [self.tip]
                self.assertFalse(self.check_ai())
        self.object["oid"] = "c" * 40
        self.tips = [self.tip]
        self.assertFalse(self.check_ai())
        self.object["oid"] = self.head
        self.entry["commit"]["verification"] = {"verified": False, "reason": "unsigned"}
        self.tips = [self.tip]
        self.assertFalse(self.check_ai())

    def test_no_protected_path_changes_or_rename_bypass(self):
        paths = [
            ".github/workflows/dco.yml", ".github/workflows/repository.yml",
            ".GITHUB/scripts/validate_dco.py", ".github/CODEOWNERS",
            "GOVERNANCE.md", "Contributing.md", "AGENTS.md", "DCO", "LICENSE",
            "THIRD_PARTY_NOTICES.md", "SECURITY.md", ".gitmodules",
            "docs/policies/ai-contributions.md", "docs/adr/new.md",
            "new-directory/LICENSE.txt", "docs/../GOVERNANCE.md",
            "/README.md", "docs//example.md", "docs\\example.md",
            "docs/example. ", "docs/\x00example.md", "docs/éxample.md",
        ]
        for path in paths:
            with self.subTest(path=path):
                self.tips = [self.tip]
                self.files = [{"filename": path, "status": "modified"}]
                self.assertFalse(self.check_ai())
        for new, old in (
            ("docs/research/example.md", ".github/workflows/dco.yml"),
            (".github/workflows/new.yml", "docs/research/example.md"),
            ("docs/research/example.md", None),
        ):
            with self.subTest(new=new, old=old):
                self.tips = [self.tip]
                self.files = [{"filename": new, "status": "renamed", "previous_filename": old}]
                self.assertFalse(self.check_ai())

    def test_bounded_complete_file_list_fails_closed(self):
        for files in ([], {}, [{}, {}], [{"filename": "README.md", "status": "unknown"}]):
            with self.subTest(files=files):
                self.tips = [self.tip]
                self.files = files
                self.assertFalse(self.check_ai())
        self.pull["changed_files"] = 2
        self.files = [
            {"filename": "docs/research/example.md", "status": "added"},
            {"filename": "docs/research/EXAMPLE.md", "status": "added"},
        ]
        self.tips = [self.tip]
        self.assertFalse(self.check_ai())

    def test_file_evidence_is_bound_to_exact_immutable_commit(self):
        for key, value in (
            ("sha", "c" * 40), ("parents", [{"sha": "c" * 40}]),
            ("commit", {"tree": {"sha": "c" * 40}}),
            ("commit", {}),
        ):
            with self.subTest(key=key), patch.dict(self.exact, {key: value}):
                self.tips = [self.tip]
                self.assertFalse(self.check_ai())
        # A complete page of 100 cannot certify a list below the policy bound.
        self.pull["changed_files"] = 99
        self.files = [{"filename": f"experiments/example-{i}.py", "status": "added"}
                      for i in range(100)]
        self.tips = [self.tip]
        self.assertFalse(self.check_ai())

    def test_safe_rename_and_normal_source_allowed(self):
        self.pull["changed_files"] = 2
        self.files = [
            {"filename": "docs/research/new-example.md", "status": "renamed",
             "previous_filename": "docs/research/old-example.md"},
            {"filename": "experiments/synthetic.py", "status": "added"},
        ]
        self.assertTrue(self.check_ai())

    def test_main_publishes_exact_head_distinguishable_non_dco_status(self):
        statuses = []
        def api(path, payload=None):
            if path == self.path:
                return deepcopy(self.pull)
            if path == self.path + "/commits?per_page=100&page=1":
                return [deepcopy(self.entry)]
            if path == f"/repos/{gate.OWNER_REPO}/statuses/{self.head}":
                statuses.append(payload)
                return {}
            return self.mock_api(path, payload)
        env = {
            "GITHUB_EVENT_PATH": "fixture.json", "GITHUB_REPOSITORY": gate.OWNER_REPO,
            "GITHUB_SERVER_URL": "https://github.com", "GITHUB_RUN_ID": "fixture",
        }
        with patch.dict(os.environ, env), patch("validate_dco.Path.read_text", return_value=json.dumps(self.event)), patch("validate_dco.api", side_effect=api):
            gate.main()
        self.assertEqual([status["state"] for status in statuses], ["pending", "success"])
        self.assertTrue(all(status["context"] == "DCO / trusted sign-off" for status in statuses))
        self.assertIn("no human DCO claim", statuses[-1]["description"])

    def test_main_rejects_ai_even_with_fabricated_author_signoff(self):
        self.entry["commit"]["message"] += "\nSigned-off-by: Fixture <fixture@example.com>"
        statuses = []
        def api(path, payload=None):
            if path == self.path:
                return deepcopy(self.pull)
            if path == self.path + "/commits?per_page=100&page=1":
                return [deepcopy(self.entry)]
            if path == f"/repos/{gate.OWNER_REPO}/statuses/{self.head}":
                statuses.append(payload)
                return {}
            self.fail(f"Unexpected API call: {path}")
        env = {
            "GITHUB_EVENT_PATH": "fixture.json", "GITHUB_REPOSITORY": gate.OWNER_REPO,
            "GITHUB_SERVER_URL": "https://github.com", "GITHUB_RUN_ID": "fixture",
        }
        with patch.dict(os.environ, env), patch("validate_dco.Path.read_text", return_value=json.dumps(self.event)), patch("validate_dco.api", side_effect=api):
            with self.assertRaises(SystemExit):
                gate.main()
        self.assertEqual([status["state"] for status in statuses], ["pending", "failure"])


if __name__ == "__main__":
    unittest.main()
