# Repository controls

Main requires a pull request, resolved conversations, passing repository CI and DCO validation, and a squash merge. Direct updates, force pushes, and deletion are blocked. A separate review ruleset requires CODEOWNER approval, discards stale approvals, and requires approval of the latest reviewable push. The founder's PR-only bypass applies to the review ruleset. Use it for founder-authored pull requests. The integrity rules still apply.

GitHub requires maintainer approval before running workflows from external contributors' forks. Review changes to workflows and scripts before allowing any such run. Repository CI runs with read-only permissions. The DCO workflow runs from the base branch, reads commit metadata from GitHub, and publishes a status to the exact PR head. It never checks out or executes PR code. Review the required status from the trusted workflow for the current head before merging. Status source restrictions identify the GitHub Actions app. A successful job from another workflow is not evidence that the trusted DCO validation ran.

Follow the [squash attribution procedure](../../CONTRIBUTING.md) to carry original sign-offs and contributor credit into the merged commit. The DCO check covers the original PR commits. The merging maintainer must review the final squash message and verify the resulting trailers.

Only the founder can create tags. Existing tags cannot be changed or deleted under the active rules. Use GitHub Releases for approved official releases and verify the final tag and attached artifacts before publishing.
