# Continuum

Continuum aims to bring seamless Apple ecosystem interoperability to Windows. It is an independent open-source project and is not affiliated with, endorsed by, or sponsored by Apple or Microsoft.

The first planned module focuses on AirPods. Goals include native-style automatic switching, simultaneous Bluetooth connections where hardware permits, intelligent audio arbitration across devices, and high-quality bidirectional audio. Native macOS behavior is the functional benchmark.

The initial AirPods module requires installation on Windows only. The iPhone must use native OS functionality. An iOS app, jailbreak, sideloading, Shortcuts, intermediary Mac or mandatory cloud server cannot be a deployment prerequisite. Any exception requires explicit founder approval. See the [Phase 1A investigation](docs/research/phase-1a/README.md) for feasibility and open validation gates.

| Status | Meaning | Current scope |
| --- | --- | --- |
| Planned | Accepted goal without a working implementation | AirPods interoperability goals above |
| Experimental | Prototype with incomplete behavior or evidence | [Read-only Windows tray shell](src/windows/README.md); no published binaries |
| Implemented | Working feature with verification pending | None |
| Verified | Documented tests pass on the claimed hardware and software | None |

Phase 0 establishes repository governance, security, and contribution policies. The experimental tray shell has a local build procedure only. There is no supported installer, compatibility claim, or stable release.

See [Contributing](CONTRIBUTING.md), [Governance](GOVERNANCE.md), [Support](SUPPORT.md), [Security](SECURITY.md), and the [engineering policy](docs/policies/engineering.md).

Continuum uses [GPL-3.0-only](LICENSE). Commercial use is permitted, and distributed derivative works must comply with applicable GPL obligations. Contributions require [DCO 1.1](DCO) sign-off. There is no CLA. See [Third-Party Notices](THIRD_PARTY_NOTICES.md) and [Trademarks](TRADEMARKS.md).
