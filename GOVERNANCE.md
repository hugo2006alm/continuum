# Governance

Continuum is an independent, founder-led project. The founder and repository owner, [@hugo2006alm](https://github.com/hugo2006alm), retains final authority over product direction, architecture, governance, security policy, contribution acceptance, maintainer appointments, repository permissions, releases, and official project branding.

Contributors participate through forks, issues, discussions, and pull requests. Contribution history, popularity, and seniority confer no automatic authority or elevated permissions.

Delegation requires all of the following:

1. An explicit request identifying the proposed responsibility and access.
2. Explicit approval from the founder.
3. A written record of scope, responsibilities, and any term or conditions. Keep sensitive permission details in an appropriate restricted record.
4. Revocable access limited to the permissions required for the approved scope.

Delegation does not transfer project or repository ownership. The founder may revoke access when its scope changes or it is no longer needed.

The founder controls official releases. A delegate may publish only when the approved scope expressly permits it and GitHub permissions enforce that scope. Official releases use protected tags. The founder may use a pull-request-only review bypass for their own changes. Required CI, trusted contribution validation (ordinary DCO or the narrow AI-only route), and branch integrity rules still apply. The founder reviews external changes as CODEOWNER.


## Owner-authorized AI-only contributions

Upon adoption of the [AI contribution policy](docs/policies/ai-contributions.md) through the existing governance and contribution requirements, the founder permits delegated AI agents acting through the founder-authorized GitHub credential to prepare and submit narrow, independently reviewed Continuum contributions containing no third-party human authorship. The founder may revoke this scope at any time. It does not delegate ownership, architecture acceptance, release authority beyond an expressly approved scope, or permission to change governance, security rules, CI/trust controls, licenses or access. It does not permit a false personal DCO certification.

The AI-only exception cannot adopt, extend or revoke itself or change the repository controls. The normal route to governance changes remains ordinary personal DCO, evaluated by the trusted validation already active on the base branch. A separately recorded repository-owner administrative policy migration is a founder decision under Governance, not a DCO certification and never a self-approved AI PR. The AI contribution policy describes the required integrity and review controls for that exceptional transition.
