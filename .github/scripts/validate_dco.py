# SPDX-License-Identifier: GPL-3.0-only
"""Validate trusted contribution authority and publish an exact-head status."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

# Keep the existing required status context. An owner-authorized AI pass is
# explicitly not a human DCO certification.
CONTEXT = "DCO / trusted sign-off"
OWNER_REPO = "hugo2006alm/continuum"
OWNER_REPO_ID = 1479511903
OWNER_ID = 88285535
WEB_FLOW_ID = 19864447
AI_SCOPE = "continuum-owner-ai-v1"
AI_TRAILERS = {
    "ai-contribution": AI_SCOPE,
    "ai-assisted-by": "Codex",
    "ai-provenance": "reviewed",
}
AI_MAX_FILES = 99
# AI-only changes cannot amend the trust/CI/license boundaries that approve
# them. Protected changes follow the ordinary personal DCO route.
PROTECTED_FILES = {
    ".gitmodules", ".gitattributes", ".gitignore", ".editorconfig",
    "agents.md", "contributing.md", "governance.md", "security.md", "dco",
    "license", "code_of_conduct.md", "third_party_notices.md",
    "trademarks.md", "support.md",
}
PROTECTED_ROOTS = (".github", "docs/policies", "docs/adr")
PROTECTED_BASENAMES = {
    "license", "license.md", "license.txt", "copying", "copying.md", "copying.txt",
    "dco", "notice", "notice.md", "notice.txt",
}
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


def has_github_signature(entry, repository):
    """Check the signature of this exact object, not just a Verified label."""
    verification = entry["commit"].get("verification") or {}
    if verification.get("verified") is not True or verification.get("reason") != "valid":
        return False

    sha = entry["sha"]
    if not valid_sha(sha):
        return False
    owner, name = repository.split("/")
    response = api("/graphql", {
        "query": COMMIT_SIGNATURE,
        "variables": {"owner": owner, "name": name, "oid": sha},
    })
    if response.get("errors"):
        raise RuntimeError("GitHub could not verify the exact commit signature")
    record = (response["data"]["repository"] or {}).get("object") or {}
    signature = record.get("signature") or {}
    # A generic Verified signature can be made with a contributor's own key.
    # Require GitHub's attestation that it signed this exact commit with its key.
    return (
        record.get("oid") == sha
        and signature.get("isValid") is True
        and signature.get("state") == "VALID"
        and signature.get("wasSignedByGitHub") is True
        and (signature.get("signer") or {}).get("databaseId") == WEB_FLOW_ID
    )


def has_dependabot_signature(entry, pull, repository):
    head_repo = pull["head"]["repo"]
    if not (
        is_dependabot(pull.get("user"))
        and head_repo
        and head_repo["id"] == pull["base"]["repo"]["id"]
        and is_dependabot(entry.get("author"))
    ):
        return False
    return has_github_signature(entry, repository)


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None


def parsed_trailers(commit):
    trailers = subprocess.run(
        ["git", "-c", "trailer.separators=:", "interpret-trailers", "--parse", "--no-divider"],
        input=commit["message"],
        encoding="utf-8",
        capture_output=True,
        check=True,
        timeout=5,
    ).stdout
    result = {}
    for line in trailers.splitlines():
        key, _, value = line.partition(":")
        result.setdefault(key.casefold(), []).append(value.strip())
    return result


def signed_off(entry, pull, repository, trailers=None):
    """Ordinary DCO: do not fall back here when the AI route is declared."""
    commit = entry["commit"]
    author = commit["author"]
    author_identity = (author["name"].strip(), author["email"].casefold())
    if trailers is None:
        trailers = parsed_trailers(commit)
    if "ai-contribution" in trailers:
        return False
    coauthors = {identity(value) for value in trailers.get("co-authored-by", ())}
    signoffs = {identity(value) for value in trailers.get("signed-off-by", ())}
    if not coauthors <= signoffs:
        return False
    return author_identity in signoffs or (
        author_identity == DEPENDABOT_AUTHOR
        and DEPENDABOT_SIGNOFF in signoffs
        and has_dependabot_signature(entry, pull, repository)
    )


def owner_account(account):
    return isinstance(account, dict) and (
        account.get("id"), account.get("login"), account.get("type")
    ) == (OWNER_ID, "hugo2006alm", "User")


def owner_repository(repo):
    return isinstance(repo, dict) and (
        repo.get("id") == OWNER_REPO_ID
        and repo.get("full_name") == OWNER_REPO
        and repo.get("fork") is False
        and owner_account(repo.get("owner"))
    )


def web_flow_account(account):
    return isinstance(account, dict) and (
        account.get("id"), account.get("login"), account.get("type")
    ) == (WEB_FLOW_ID, "web-flow", "User")


def allowed_ai_path(path):
    if not isinstance(path, str) or not 1 <= len(path) <= 512:
        return False
    # Paths must be unambiguous both in Git and on the Windows target.
    if any(not 32 <= ord(char) < 127 or char in '\\:*?"<>|' for char in path):
        return False
    if any(part in ("", ".", "..") or part.endswith((".", " "))
           for part in path.split("/")):
        return False
    normalized = path.casefold()
    return (
        normalized not in PROTECTED_FILES
        and normalized.rsplit("/", 1)[-1] not in PROTECTED_BASENAMES
        and not any(
            normalized == root or normalized.startswith(root + "/")
            for root in PROTECTED_ROOTS
        )
    )


def main_tip(repository):
    ref = api(f"/repos/{repository}/git/ref/heads/main")
    obj = ref.get("object") or {}
    if ref.get("ref") != "refs/heads/main" or obj.get("type") != "commit" or not valid_sha(obj.get("sha")):
        raise ValueError("Could not verify the current main commit")
    return obj["sha"]


def owner_ai_contribution(entry, pull, repository, event, pull_path, trailers):
    """Authorize one narrowly scoped, owner-authenticated AI commit.

    This proves the configured GitHub authority and metadata, not human DCO,
    independent review, code origin or license rights. Those obligations are
    separately required by governance. Never execute PR code in this check.
    """
    if any(trailers.get(key) != [value] for key, value in AI_TRAILERS.items()):
        return False
    if "signed-off-by" in trailers or "co-authored-by" in trailers:
        return False  # AI-only route; mixed human authors use DCO.
    number = event.get("number")
    if (
        repository != OWNER_REPO
        or type(number) is not int or number < 1
        or pull.get("number") != number
        or pull_path != f"/repos/{OWNER_REPO}/pulls/{number}"
        or event.get("action") not in ("opened", "synchronize", "reopened", "ready_for_review", "edited")
        or not owner_repository(event.get("repository"))
        or not owner_account(event.get("sender"))
        or not owner_account(pull.get("user"))
        or not owner_repository(pull["head"].get("repo"))
        or not owner_repository(pull["base"].get("repo"))
        or pull["base"].get("ref") != "main"
        or not isinstance(pull["head"].get("ref"), str)
        or not re.fullmatch(r"ai/[a-zA-Z0-9._/-]{1,100}", pull["head"]["ref"])
        or type(pull.get("commits")) is not int or pull["commits"] != 1
        or entry["sha"] != pull["head"]["sha"]
        or entry["sha"] != event["pull_request"]["head"]["sha"]
        or not owner_account(entry.get("author"))
        or not web_flow_account(entry.get("committer"))
        or not valid_sha(entry["sha"])
    ):
        return False
    parents = entry.get("parents")
    count = pull.get("changed_files")
    if (
        not isinstance(parents, list) or len(parents) != 1
        or not isinstance(parents[0], dict) or not valid_sha(parents[0].get("sha"))
        or type(count) is not int or not 1 <= count <= AI_MAX_FILES
    ):
        return False
    # One commit directly on current main prevents intermediate hidden changes.
    tip = main_tip(repository)
    if parents[0]["sha"] != tip:
        return False
    if not has_github_signature(entry, repository):
        return False
    # Fetch file metadata for the immutable commit SHA, not a mutable PR
    # diff (the head could change and change back during a PR-file lookup).
    # Our bound is strictly below a 100-file page; a possibly truncated full
    # page is rejected. Compare the exact commit's parent/tree and PR count.
    exact = api(f"/repos/{repository}/commits/{entry['sha']}?per_page=100&page=1")
    if not isinstance(exact, dict) or exact.get("sha") != entry["sha"]:
        return False
    exact_parents = exact.get("parents")
    tree = (entry["commit"].get("tree") or {}).get("sha")
    if (
        not isinstance(exact_parents, list) or len(exact_parents) != 1
        or not isinstance(exact_parents[0], dict) or exact_parents[0].get("sha") != tip
        or not valid_sha(tree)
        or ((exact.get("commit") or {}).get("tree") or {}).get("sha") != tree
    ):
        return False
    files = exact.get("files")
    if not isinstance(files, list) or len(files) != count or len(files) > AI_MAX_FILES:
        return False
    # Only filenames/statuses are inspected; do not execute PR contents.
    seen = set()
    for file in files:
        if not isinstance(file, dict) or file.get("status") not in ("added", "removed", "modified", "renamed"):
            return False
        path = file.get("filename")
        old = file.get("previous_filename")
        if not allowed_ai_path(path) or path.casefold() in seen:
            return False
        seen.add(path.casefold())
        if file["status"] == "renamed":
            if not allowed_ai_path(old):
                return False
        elif old is not None:
            return False
    # A concurrent base change invalidates this exact one-commit comparison.
    return main_tip(repository) == tip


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

    status("pending", "Checking trusted contribution authority.")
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
        used_ai = False
        for entry in commits:
            try:
                trailers = parsed_trailers(entry["commit"])
                if "ai-contribution" in trailers:
                    if owner_ai_contribution(
                        entry, current, os.environ["GITHUB_REPOSITORY"], event, pull, trailers
                    ):
                        used_ai = True
                        continue
                elif signed_off(entry, current, os.environ["GITHUB_REPOSITORY"], trailers):
                    continue
            except ValueError:
                pass
            invalid.append(entry["sha"])
        # A changed head cannot inherit the result. The exact SHA remains the
        # only status target; its own event validates the new head.
        if api(pull)["head"]["sha"] != head:
            raise ValueError("PR head changed during contribution validation")
        if invalid:
            status("failure", "Missing or invalid contribution authority. See workflow run.")
            sys.exit("Invalid contribution authority on: " + ", ".join(invalid))
    except Exception:
        status("error", "Could not verify the exact PR commit list. See workflow run.")
        raise
    if used_ai:
        status("success", "Owner-authorized AI contribution validated; no human DCO claim.")
    else:
        status("success", "All PR commits have valid DCO sign-offs.")


if __name__ == "__main__":
    main()
