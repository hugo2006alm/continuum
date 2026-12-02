# SPDX-License-Identifier: GPL-3.0-only
"""Validate DCO on GitHub's PR commit records and publish a head commit status."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

CONTEXT = "DCO / trusted sign-off"
IDENTITY = re.compile(r"([^<>]+?)\s*<([^<>\s]+)>")
DEPENDABOT_ID = 49699333
DEPENDABOT_AUTHOR = (
    "dependabot[bot]", "49699333+dependabot[bot]@users.noreply.github.com"
)
DEPENDABOT_SIGNOFF = ("dependabot[bot]", "support@github.com")
COMMIT_SIGNATURE = """
query($owner: String!, $name: String!, $oid: GitObjectID!) {
  repository(owner: $owner, name: $name) {
    object(oid: $oid) {
      ... on Commit {
        oid
        signature { isValid state wasSignedByGitHub signer { databaseId } }
      }
    }
  }
}
"""


def api(path, payload=None):
    request = Request(
        os.environ["GITHUB_API_URL"] + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def identity(value):
    match = IDENTITY.fullmatch(value.strip())
    if not match:
        raise ValueError("Invalid contributor trailer")
    return match[1].strip(), match[2].casefold()


def is_dependabot(account):
    return bool(account) and (
        account.get("id"), account.get("login"), account.get("type")
    ) == (DEPENDABOT_ID, DEPENDABOT_AUTHOR[0], "Bot")


def has_dependabot_signature(entry, pull, repository):
    head_repo = pull["head"]["repo"]
    if not (
        is_dependabot(pull.get("user"))
        and head_repo
        and head_repo["id"] == pull["base"]["repo"]["id"]
        and is_dependabot(entry.get("author"))
    ):
        return False
    verification = entry["commit"].get("verification") or {}
    if verification.get("verified") is not True or verification.get("reason") != "valid":
        return False

    sha = entry["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        return False
    owner, name = repository.split("/")
    response = api("/graphql", {
        "query": COMMIT_SIGNATURE,
        "variables": {"owner": owner, "name": name, "oid": sha},
    })
    if response.get("errors"):
        raise RuntimeError("GitHub could not verify the Dependabot commit signature")
    record = (response["data"]["repository"] or {}).get("object") or {}
    signature = record.get("signature") or {}
    # A generic Verified signature can be made with a contributor's own key.
    # Require GitHub's attestation that it signed this exact commit with its key.
    return (
        record.get("oid") == sha
        and signature.get("isValid") is True
        and signature.get("state") == "VALID"
        and signature.get("wasSignedByGitHub") is True
        and (signature.get("signer") or {}).get("databaseId") == 19864447  # web-flow
    )


def signed_off(entry, pull, repository):
    commit = entry["commit"]
    author = commit["author"]
    author_identity = (author["name"].strip(), author["email"].casefold())
    coauthors = set()
    signoffs = set()
    trailers = subprocess.run(
        ["git", "-c", "trailer.separators=:", "interpret-trailers", "--parse", "--no-divider"],
        input=commit["message"],
        encoding="utf-8",
        capture_output=True,
        check=True,
        timeout=5,
    ).stdout
    for line in trailers.splitlines():
        key, _, value = line.partition(":")
        if key.casefold() == "co-authored-by":
            coauthors.add(identity(value))
        if key.casefold() == "signed-off-by":
            signoffs.add(identity(value))
    if not coauthors <= signoffs:
        return False
    return author_identity in signoffs or (
        author_identity == DEPENDABOT_AUTHOR
        and DEPENDABOT_SIGNOFF in signoffs
        and has_dependabot_signature(entry, pull, repository)
    )


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    repository = "/repos/" + os.environ["GITHUB_REPOSITORY"]
    number = int(event["number"])
    head = event["pull_request"]["head"]["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", head):
        sys.exit("Invalid PR head SHA")
    pull = f"{repository}/pulls/{number}"
    current = api(pull)
    if current["head"]["sha"] != head:
        print("PR head changed. The new head is validated by its own event.")
        return

    def status(state, description):
        api(f"{repository}/statuses/{head}", {
            "state": state,
            "context": CONTEXT,
            "description": description,
            "target_url": (
                f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
                f"/actions/runs/{os.environ['GITHUB_RUN_ID']}"
            ),
        })

    status("pending", "Checking commit author and co-author sign-offs.")
    try:
        count = current["commits"]
        if not 1 <= count <= 250:
            raise ValueError("PR must have between 1 and 250 commits")
        commits = []
        for page in range(1, (count + 99) // 100 + 1):
            commits.extend(api(f"{pull}/commits?per_page=100&page={page}"))
        if (
            len(commits) != count
            or commits[-1]["sha"] != head
            or len({entry["sha"] for entry in commits}) != count
            or api(pull)["head"]["sha"] != head
        ):
            raise ValueError("PR commit list did not match the event head")
        invalid = []
        for entry in commits:
            try:
                if signed_off(entry, current, os.environ["GITHUB_REPOSITORY"]):
                    continue
            except ValueError:
                pass
            invalid.append(entry["sha"])
        if invalid:
            status("failure", "Missing or invalid DCO sign-off. See workflow run.")
            sys.exit("Invalid DCO sign-off on: " + ", ".join(invalid))
    except Exception:
        status("error", "Could not verify the exact PR commit list. See workflow run.")
        raise
    status("success", "All PR commits have valid DCO sign-offs.")


if __name__ == "__main__":
    main()
