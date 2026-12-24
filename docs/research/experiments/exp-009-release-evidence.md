# EXP-009 — Windows release evidence and rollback intake

**Offline research, 2026-12-24.** Proposal for [#38](https://github.com/hugo2006alm/continuum/issues/38),
[#39](https://github.com/hugo2006alm/continuum/issues/39) and
[#40](https://github.com/hugo2006alm/continuum/issues/40). Base: commit
`82ef35de5cf92b56d2511bba1f2fdf1ceede5169`, tree
`fbb7b080053278eceda630bcc488836b60f539f7`. This is a research procedure
and synthetic intake check, not an [ADR](../../adr/README.md), installer,
updater, trust implementation, or release approval. No real device, Apple
account, installer, signing service, driver, playback, mic, or privacy
setting was accessed or changed.

## 1. What is known now

**Repository observation.** The base has research and repository policy, not
a shipped Windows application, driver package, SBOM, installer or signed
update channel. Both [Repository CI](../../../.github/workflows/repository.yml)
and [trusted sign-off](../../../.github/workflows/dco.yml) pin
`actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1);
[third-party notices](../../../THIRD_PARTY_NOTICES.md) still name the prior
v6.0.2 commit. The [exact upstream v7.0.1 license](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/LICENSE)
is MIT. This is drift in the **build-only reference inventory**, not
evidence of a shipped dependency or a changed license. Correct the notice
in a separate, ordinary DCO change because the
[AI-only path](../../policies/ai-contributions.md) does not cover that
control file. In future, compare both workflow `uses:` entries and toolchain
pins against the supply-chain inventory at the exact reviewed head.

**Physical holds.** [#20–25](https://github.com/hugo2006alm/continuum/issues/14)
still precede a route decision. [EXP-008](exp-008-audio-intent-shadow.md) is a
passive/synthetic policy; it cannot establish a native execution fence or
safe transport. Neither the signed source commit nor this research can
satisfy [#32](https://github.com/hugo2006alm/continuum/issues/32) or
[#35](https://github.com/hugo2006alm/continuum/issues/35). No stable package
is eligible until both mandatory parity gates and the rest of #40 pass.

## 2. Distribution choices after the transport ADR

| Route approved by #22 | Supply-chain requirements | No-go or safe fallback |
|---|---|---|
| User-mode only, stock Windows Bluetooth/audio | Signed x64 installer and all applicable executable payloads; verify installed/hydrated/update paths, service privileges and integrity separately. Prefer fewer components. Evaluate format/installer after the service and update model are known. | Do not smuggle a test driver through the user-mode package. Unsupported OS/adapter/firmware does not enable switching and retains stock manual audio. |
| Narrow, service-specific production driver | Same app verification **plus** exact INF, catalog, covered driver/payload hashes, Microsoft signature, OS/build and HVCI/Memory Integrity compatibility. Identify supported signing/distribution route with Microsoft before commitment. Separate opt-in from app install; validate bind/recovery on approved bench and clean secured Windows. | A developer signature, successful catalog parse, or installation on a specially provisioned host does not qualify. If safe signed servicing or verified native unbind/restore is unavailable, ship no stable feature on this route. |
| Whole-radio replacement or other unmodeled deployment | Outside EXP-009. Needs a separately approved architecture, explicit recovery for every affected native device/HID path, lawful distributable inputs and exact issue acceptance. | No inference from the narrow-driver row and no stable release on the basis of an intake receipt. |

**Official facts, verified 2026-12-24.** [Microsoft SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)
uses a specified trust policy for signature verification; its
[driver-release verification examples](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/verifying-the-release-signature)
distinguish embedded signatures and catalog membership. For a future
approved artifact, verify the expected publisher/chain, timestamp and
revocation under the stated target policy; for a profile driver verify
the actual returned catalog and covered files, not just the app EXE.
[Microsoft's dashboard guidance](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/driver-signing-offerings)
distinguishes attestation signing from HLK certification. Retail attestation-
signed drivers are not published via Windows Update under the documented
[attestation route](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/code-signing-attestation).
Confirm the exact deployment/servicing route and costs with the founder;
do not infer eligibility or enroll. Test with Secure Boot, platform trust,
and [Memory Integrity](https://learn.microsoft.com/en-us/windows-hardware/test/hlk/testref/driver-compatibility-with-device-guard)
enabled. Signature verification by itself cannot prove compatible operation
or safe recovery.

## 3. Separate receipts for separate claims

Obtain the exact reviewed commit **and** tree, workflow revision and run
attempt, Windows x64 target, final signed installer digest, and (if
applicable) Microsoft-returned driver package digest. Obtain these review
anchors from independently verified records, not from the intake kit. If build, vendor return, signing,
or repackaging changes any bytes, retain the input/output transformation
record; verify and attest the **final** bytes, not just a similarly named
unsigned file. If anything changes, generate a new candidate and re-run
affected checks; do not copy old receipts to the new identity. A packaging
only change still needs final package verification and the applicable
installed product checks.

| Receipt | Required independent review of the final candidate |
|---|---|
| `approved-route` | #22 approved ADR with transport feasibility, evidence that the route used in the installer matches the reviewed implementation and limitations, and no open native settlement/fence defect. Separate repo review and exact-head required CI from that approval. |
| `installer-signature` | Verify final installer, separately delivered updates and applicable installed executables using the Windows trust policy and expected publisher; record verifier, policy, output and clock without secrets. Do not equate any valid certificate, DCO or Git signature with an approved publisher. |
| `build-provenance` | Verify an artifact attestation against final bytes, expected source commit/ref, independently trusted repository and allowed signer workflow/builder; record run and attempt plus pinned workflow/actions/compiler/SDK inputs. Rebuild from clean inputs; compare reproducible unsigned payload bytes where possible and link every intentional signing/timestamp transformation to the final artifact hash. A GitHub attestation is not a Windows platform signature or proof of review. [GitHub attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) · [Verification policy options](https://cli.github.com/manual/gh_attestation_verify) |
| `inventory-and-license` | Generate an [SPDX inventory](https://spdx.github.io/spdx-spec/v2.3.1/package-information/) against actual final payloads. Compare unpacked files (including vendored/embedded transitive components, installer/updater helpers and any driver), source resolution and license data. Separate shipped components from build-only tools, platform-provided prerequisites, and merely consulted upstream research. Bind SBOM bytes to final installer with a verified attestation or equivalent approved provenance; a syntactically valid SBOM is not proof of completeness or redistribution rights. |
| `audible-handoff-call-lifecycle` | Separate actual, consented physical observation covering [#28](https://github.com/hugo2006alm/continuum/issues/28)–[#31](https://github.com/hugo2006alm/continuum/issues/31) and [#37](https://github.com/hugo2006alm/continuum/issues/37): independently establish automatic audible handoff from phone to PC **and** PC to phone, with deliberate media versus transient notifications and idle intervals, actual incoming/answer/reject/mute/end calls on both hosts, overlapping media/call demand, no active-call steal, correct correlated post-call restoration only when the prior media demand is still relevant and no newer manual choice or competing call supersedes it, and manual/competing-host choices. Exercise boot, shutdown, sleep/resume, case, one-earbud, disconnect/reconnect, third host and the required lifecycle soak; verify actual audible routes, absence of unintended moves, and native recovery. Record each attempt/failure, latency distribution (not just protocol response time), the proposed #37 30 consecutive transitions in each direction and 8-hour lifecycle soak, hardware/firmware, primary A3439/RZ616, the second supported model/adapter before broader claims, and the consented macOS baseline. The proposed median ≤2 s/p95 ≤5 s targets remain subject to that documented reference, never a parity waiver. This is separate from signed packaging, synthetic policy/fault review, notice/Undo and simultaneous duplex; a passing one of those cannot satisfy it. |
| `native-notice-and-undo` | On representative consented, secured hardware, observe **native iPhone** automatic-switch notice, execute Undo, and independently verify the prior audible route at both 3 and 30 seconds; compare the macOS reference. App/tray indication, command success and audio on the wrong host are not substitutes. |
| `hd-stereo-and-airpods-mic` | In the **same active interval** on representative hardware, independently identify the AirPods as the actual input and verify sustained distinct left/right full-quality render, intelligible high-quality mic and continuity/latency against [#34](https://github.com/hugo2006alm/continuum/issues/34) and #35, including the #37 30-minute duplex run. A selected endpoint label, sequential tests, HFP quality or external mic are not substitutes. |
| `clean-install-and-servicing` | Fresh stock protected target, standard-user install path and documented least privilege, install/update and restart, mismatched and unavailable package handling, and actual normal audio/HID afterward. Reproduce support boundaries rather than generalizing from one machine. |
| `rollback-and-stock-restore` | Below: actual out-of-process recovery, settle/restore or explicit supported manual recovery, including native audio, HID, protections and existing bonded pairing after uninstall or failed apply. Recovery is not an older version number. |
| `fault-and-privacy-regression` | [#36](https://github.com/hugo2006alm/continuum/issues/36) fault cases, pending-command fence and independent adversarial review; scoped diagnostic consent, retention, documented support and limitations. Check the separate physical receipts' coverage against #37 instead of substituting this fault review. No raw speech, Bluetooth identifiers, secrets, or private host identity in public evidence. |
| Driver only: `driver-catalog-and-integrity`, `driver-bind-and-unbind` | Exact approved Microsoft catalog/build/coverage and HVCI under the protected physical target; separate explicit approval for binding trials, exact matched device/function, and recovery of ordinary native operation/paired routes after failure, restart/update, or uninstall. |

For each upstream component record exact origin/revision, file-level grant
and copyright notices, relationship to the package and local modifications.
Examples in the [research register](../phase-1a/sources.md) are leads, not
reuse approvals; neither GPL labeling at a repository root nor a shared
protocol observation establishes permission for every named file, codec,
sample, asset or bundled binary. Hold unknown or incompatible items and
record an actual packaging/license review. For a covered GPL distribution
prepare the exact machine-readable Corresponding Source and applicable
build/install materials and notices with a compliant delivery method, not
just a link to a moving repository branch. See the [project GPL-3.0 license,
sections 1 and 6](../../../LICENSE) and
[third-party notices](../../../THIRD_PARTY_NOTICES.md); obtain owner/legal
review for unresolved cases. No dependency or license grant is adopted here.

## 4. Update and recovery design to validate, not instructions to execute

1. **Stage, validate, then act.** Use an established updater with maintained,
   authenticated metadata rooted in pinned publisher trust; separate normal
   update authorization from recovery. Metadata must bind the channel,
   architecture, version, expiry and artifact digest. Persist an already-
   accepted version for normal updates; reject stale, lower, wrong-channel,
   expired or untrusted packages. Maintain planned key rotation and offline
   recovery. [TUF specification](https://theupdateframework.github.io/specification/latest/)
   is a reference for these properties, not an implementation choice.
2. **Journal the transaction separately from the service.** Stage the new
   package without enabling any route. Review disk/config compatibility and
   the authenticated known-good rollback package, if one exists. Quiesce
   Continuum, require native fence settlement, then change only the relevant
   approved bindings/components. Reboot or restart when the approved
   packaging model requires it; stop on ambiguous device/ownership, transport
   state or settling. A crash, timeout or lost handle never authorizes a
   retry or new automatic switch.
3. **Verify and recover by exact identity, not a version guess.** Post-apply
   verify installed identities, default/manual routes, approved pairing and
   unaffected devices; a failed check disables Continuum control and
   enters recovery. A deliberate, authorized recovery can select an
   independently verified and still trusted known-good package, separate
   from the ordinary update path. If there is no previous trustworthy
   version (including first release), recovery means verified removal
   of Continuum and restoring stock behavior, not inventing a downgrade.
   Never fall back to an unsigned driver, change trust settings, re-pair
   automatically, or touch non-target bindings. If stock cannot be
   independently verified, retain explicit hold and documented manual support.
4. **Exercise observable failures.** Retry once only after the previous
   transaction is definitively settled and the user-authorized operation
   permits it. Test interruption before staging, during apply and after
   activation; prevented downgrade; unavailable previous artifact; locked/
   incompatible config; new driver rejected with protections on; unplug or
   suspend; service dead; update/uninstall/reboot leaving existing pairing,
   HID, native render and mic intact. Use a protected clean system plus the
   authorized physical bench; a VM/package-only run cannot cover real audio.

## 5. Portable experiment: an intake, never an evaluator

[release_evidence.py](tools/release_evidence.py) and
[test_release_evidence.py](tools/test_release_evidence.py) use the Python
standard library. Supply a dedicated static kit directory on a trusted
local filesystem; never point the tool at unreviewed archive extraction,
active/mutable directories or collections of raw diagnostics. Fixed
basenames only are opened for bounded, read-only byte comparison, never
executed, extracted or accessed over the network. The script does not read
the contents of a receipt as a claim; each receipt is an opaque byte string
with a separately declared class and candidate binding. Release reviewers
must inspect and verify its original source. Example replay:

```sh
python3 -m unittest discover -s docs/research/experiments/tools -p test_release_evidence.py
python3 docs/research/experiments/tools/release_evidence.py KIT_DIRECTORY \
  --expected-commit REVIEWED_COMMIT --expected-tree REVIEWED_TREE \
  --expected-build-run RUN_ID/ATTEMPT \
  --expected-installer-sha256 INDEPENDENT_INSTALLER_HASH \
  --as-of 2026-12-24T05:10:00Z
```

- `kit.json` is UTF-8 JSON with exactly `schema: 1`, `kind: synthetic`
  or `claimed-candidate`, a `candidate` and a list of `receipts`. See
  the test fixture for a complete synthetic kit. Its project identity,
  platform, exact commit and tree, stable version, CI run/attempt,
  candidate sealing time, route and installer and driver SHA-256 form a
  single candidate tuple. Driver digest is null in user-mode.
- Store exact binary bytes as `installer.bin` and, for the narrow
  driver route only, `driver-package.bin` (also provide the separately
  recorded digest with `--expected-driver-package-sha256`). Give each receipt its own
  `GATE.receipt` bytes and declare its gate, candidate tuple (`subject`),
  kind, evidence class (`source`), time `at` in UTC, reported status
  (`pass`, `fail`, `hold`, `unknown`) and `sha256`. The audible
  handoff/call/lifecycle, native notice/Undo and simultaneous stereo/mic
  physical observations each require their own passing receipt for even
  structural completeness under either deployment route. Candidate receipt
  issuance must follow or coincide with freezing final bytes and not
  exceed a reviewer-provided cutoff. Reusing the same physical trial is
  allowed when applicable, but use distinct receipts with the actual
  scope and links to the original evidence; duplicate gate or digest is
  an invalid kit. A claimed UTC time is not a trusted timestamp.
- Native Windows portability correction, 2026-12-24: the previous
  path `lstat` versus open `fstat` comparison included `st_ctime_ns`.
  A static synthetic file on Windows 11 / NTFS / Python 3.14.5 showed
  distinct values for that field even when volume, file index, size,
  creation time and last-write time agreed. This rejected ordinary kits
  before hashing. The cross-API Windows identity now compares the
  documented volume/file index, `st_birthtime_ns`, size, last-write time,
  link count, type and attributes. Missing stable identity or creation-time
  support fails closed; use a local supported filesystem and Python 3.12+.
  The full same-API path/path and descriptor/descriptor checks still
  include `ctime`. On Windows, use a read-only `CreateFileW` handle with
  `FILE_FLAG_OPEN_REPARSE_POINT` at the final path component, permit only
  read sharing, verify ordinary disk-file attributes and compare native
  `FileBasicInfo` change/write/creation metadata before and after the
  bounded read. A changed path, mismatched object, reparse point, concurrent
  data writer, incompatible share or missing supported metadata rejects the
  kit; no retry or fallback to less complete identity is provided. These
  checks are conservative observations on a static, local trusted kit,
  not authenticated origin, an atomic snapshot of all kit files, hostile
  parent-directory confinement, nor a defence against every attribute-only
  or privileged filesystem operation. Do not review live/mutable, remote,
  cloud-placeholder or untrusted archive locations. The synthetic
  substitution, symlink, identity and sharing regressions do not establish
  product operation or physical parity. See [Python `os.stat_result`](https://docs.python.org/3.14/library/os.html#os.stat_result),
  [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew),
  [FILE_BASIC_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_basic_info).
- Invalid schema, input, anchor, detectable transplants or byte mismatch
  return exit 2. Any missing or nonpassing receipt returns exit 1 if
  otherwise well-formed. Exit 0 means no structural issues were detected
  in this bounded experiment ("independent verification required").
  Test fixtures prove even fictitious external evidence can be structurally
  consistent. Do **not** make this exit code a publication gate or infer a
  pass for signature, licensing, SBOM completeness, compatible install,
  telemetry, native parity or approval.

**Current decision: HOLD for stable v1.0.** Only offline replay is
demonstrated. The next physical unblock remains authorized positive
calibration, then the bonded stock Windows comparison and #22 decision.
Do not start a package/signing enrollment, enable a driver or native
transport, promote a release or close issues based on this experiment.
