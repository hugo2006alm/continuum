# Contributing to Continuum

1. Open a [discussion](https://github.com/hugo2006alm/continuum/discussions) or issue for substantive proposals. Report vulnerabilities through [private reporting](SECURITY.md).
2. Fork the repository, branch from `main`, and keep the change focused. Use English for project documentation and Conventional Commits for commit subjects.
3. Sign off on every commit with `git commit -s`. Use the same name and email in your commit author identity and sign-off. A GitHub noreply address is acceptable. For co-authored changes, list each co-author and obtain their actual sign-off before submitting. Read [DCO 1.1](DCO) before certifying. Do not sign on someone else's behalf.
4. Run relevant validation and describe the results in your pull request. For Phase 0, review Markdown changes and links. Run `python3 .github/scripts/validate_repository.py` and `ruby .github/scripts/validate_yaml.rb` from the repository root. Document any check you could not run. Future implementation PRs must include tests or reproducible validation suited to the change, with hardware and OS versions for compatibility claims.
5. Open a pull request against `main`. Describe the problem, change, test evidence, licensing and security impact, and any linked issue or ADR. Keep review conversations in the PR and address requested changes before merge.

Use the [ADR process](docs/adr/README.md) for significant technical choices. Follow the [engineering policy](docs/policies/engineering.md) and record third-party provenance, exact upstream revisions, notices, and license compatibility as described in [Third-Party Notices](THIRD_PARTY_NOTICES.md).

Review and test AI-assisted contributions yourself. Disclose material AI assistance, confirm provenance and licensing, and remove any content you lack the rights to submit. Do not submit outputs you cannot explain or verify. Never send secrets, private captures, unpublished vulnerability details, or proprietary materials to an AI service. You remain responsible for every contribution and its DCO certification.

Collect the minimum diagnostic data needed and redact identifiers, credentials, private keys, and bystander data before sharing. Publish scrubbed fixtures only when you have permission to share them.

Maintainers squash merge through a pull request. Before merging, preserve all original `Signed-off-by` trailers, attribute contributors as the primary author or via `Co-authored-by` trailers, and include the merging maintainer's own sign-off. Use identities already published by the contributors in the PR. Keep trailers together at the end of the resulting commit message and check them against the source commits. GitHub's default squash message is a starting point for this review.

Contributions are made under [GPL-3.0-only](LICENSE) and certified under [DCO 1.1](DCO). Continuum uses no Contributor License Agreement.
