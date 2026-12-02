# SPDX-License-Identifier: GPL-3.0-only
"""Regression tests for the trusted DCO validator."""

from copy import deepcopy
import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
