# Owner-authorized AI-only contribution policy

This policy takes effect only after the founder formally adopts it through the
ordinary DCO route or the explicit administrative migration described below. It defines a narrow alternative to a
personal sign-off for AI-only contributions to
[Continuum](https://github.com/hugo2006alm/continuum), not an exemption from
the [GPL-3.0-only project license](../../LICENSE), provenance, review,
security, CI or branch integrity. The [DCO document](../../DCO) remains
verbatim and continues to govern ordinary contributions.

## Authority and accountability

Continuum remains founder-led. The founder permits explicitly delegated AI
agents acting through the founder-authorized GitHub credential to prepare and
submit AI-generated changes within the founder's approved scope. This is a
revocable standing authorization in this repository only. It does not imply
the founder personally authored, reviewed or DCO-certified each generated
commit. It does not authorize another account, a fork, unrelated work,
access elevation, external communications, expenditures, hardware/radio/driver
operations, collection of private data, accepting an ADR, or a release beyond
the permissions specifically granted under [Governance](../../GOVERNANCE.md).

An AI-only contribution contains AI-generated project work with no separate
human contributor whose authorship requires certification. Any human or
mixed human/AI contribution, including external contributors and any material
human co-author, uses the ordinary DCO procedure. Human contributors may
disclose AI assistance in their ordinary commits; they must personally satisfy
DCO for the contribution. The existing authenticated Dependabot rule remains
unchanged.

The delegated process must review the source and verify the rights needed to
submit all material under GPL-3.0-only. Record independently authored material,
material AI assistance, exact upstream revisions and notices for any referenced
or incorporated third-party work, and license compatibility. Do not incorporate
proprietary, leaked, private, incompatible, unattributed or uncertain material.
The AI authorization and provenance review record are not a personal
certificate or an automatic legal determination of copyright ownership.
The founder remains responsible for contribution acceptance and publication.
Follow the [third-party notices](../../THIRD_PARTY_NOTICES.md) and
[engineering policy](engineering.md).

## Authenticated AI route

A single AI-only commit must include these exact trailers in its final trailer
block. The tool records the provenance review only after performing it.

```text
AI-Contribution: continuum-owner-ai-v1
AI-Assisted-By: Codex
AI-Provenance: reviewed
```

This version covers the founder-authorized Codex route only. Do not include
`Signed-off-by` or `Co-authored-by` trailers on this AI-only route, and
never invent a human sign-off. Preserve the trailers and actual AI credits
when squashing. A mixed or differently attributed change requires an ordinary
genuine human DCO contribution instead.

The trusted base-branch validator checks:

- The actual repository and owner account identities, the same-repository
  PR and its owner-account author, authenticated GitHub event sender, and
  commit author. Forks, other accounts, and spoofed names or emails are not
  eligible.
- One commit on an `ai/...` branch directly based on current `main`; no
  merge commits or mixed human/AI commit stack. If main moves, create and review
  a newly signed candidate against the new main. Open/update the PR through
  the owner-authorized credential.
- The commit must be created by GitHub as the authenticated owner, using
  the GitHub-signed commit interface (see
  [GitHub createCommitOnBranch](https://docs.github.com/en/graphql/reference/commits)).
  Verify the exact commit object with both GitHub REST verification and GraphQL
  GitHub signature attestation, the GitHub web-flow signer/committer, and the
  actual associated owner identity. Generic author text or a locally supplied
  signature labeled Verified is not sufficient. No owner credential or key is
  copied into project files. A missing or mismatched observation fails closed.
- The exact immutable commit's complete bounded changed-file metadata (maximum
  99, below a potentially truncated 100-file page), corroborated against its
  parent/tree and the PR file count, including previous names of renames. AI-only contributions cannot change `.github/`, trust
  scripts, CI/workflows, governance, security/license/community/provenance
  control files, Git configuration files, `docs/policies/` or `docs/adr/`.
  Changes to these paths remain ordinary personal DCO contributions, even if
  otherwise owner-authorized AI helped prepare them. Split a PR if required.
  Uncertain file paths or partial API data do not establish authorization.

The existing required status context remains `DCO / trusted sign-off` so
branch protection stays intact. The status description explicitly distinguishes
owner-authorized AI from genuine personal DCO. The workflow loads trusted code
from the base branch and inspects metadata only; it never executes PR code.
See [GitHub signature metadata](https://docs.github.com/en/graphql/reference/git)
and [pull_request_target security](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).
A passing status verifies this configured GitHub authority route, not actual
human DCO, code origin, legal rights, independent review or runtime safety.

## Review, adoption and revocation

For every AI-only PR, record the scope/issue, material AI assistance, provenance
review and restrictions, requested change, and exact head SHA. A separate
reviewer that did not author the change must review that exact head, tests,
licensing and security; record the findings and resolutions before merge.
A separate independent agent is permitted for a delegated AI contribution.
Re-review after any head change. Run the normal required CI, tests and
applicable native/real-entry-point checks, and resolve outstanding blockers.
Do not use the owner's review bypass to evade this independent review or any
required CI or integrity control. A passing metadata status alone is not
approval to merge or publish. The founder's power to review external
contributions and final authority over architecture and releases is unchanged.

This is a prospective policy, not retroactive certification of old unsigned
commits. A prior contribution can only be reconsidered as a new authorized
candidate with independently reviewed provenance, rights and attribution,
without falsifying its history. Do not rewrite or invent DCO trailers.

To adopt or change this policy, the normal route is the founder's personal
review and genuine DCO sign-off on the exact governance contribution under the
rules already active on current `main`. The current trusted validator cannot
use a policy proposed in the same PR to authorize that PR. The authorized AI
route never qualifies its own trust or governance changes.

If the founder chooses a different administrative policy migration, that is
a separate, explicit and recorded repository-owner governance decision, not a
DCO certification or a self-approved AI PR. Any such transition must identify
the exact independently reviewed owner-signed governance head, retain PR,
review, repository CI, conversation, history and other integrity protections,
and restore the required trusted contribution check before any other changes
are accepted. Do not report the old DCO check as passed, grandfather an
unrelated failing PR, disable a broad ruleset, or use a blanket bypass. A
transition cannot authorize routine removal of controls. Only after the
properly authorized governance change is merged and the new required check is
active may the new route be used. Verify the new trusted exact-head status on
the first eligible PR before merging it.

Revocation is a founder decision and immediately ends delegation; enforce
continued repository history or validator changes through ordinary DCO or a
separately recorded owner administrative policy decision as above. Pending AI
changes must not be published after revocation.
