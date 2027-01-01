# EXP-005A - Startup, restart and wake observation ledger

**Offline preparation, 2026-12-28.** Partial work for [#31](https://github.com/hugo2006alm/continuum/issues/31) and [#37](https://github.com/hugo2006alm/continuum/issues/37), independent of the experimental tray shell. The [December 2 observation](exp-005-shutdown-2026-12-02.md) found an audible iPhone interruption before Windows video playback on a Fast Startup path; it did not establish exact Bluetooth timing or full shutdown. This is a separate, prospective observation ledger; it makes no additional physical claims.

The [offline reducer](tools/lifecycle_startup.py) handles a deliberately narrow acceptance problem: an already bonded Windows host and iPhone must not disturb audibly playing iPhone audio while Windows starts or wakes without a deliberate Windows playback/route request. Pairing, a connected endpoint, a player event or the absence of app-issued commands cannot prove audibility. A stock competing-host failure is useful evidence, not a result to omit. Keep the existing paired configuration and use supported native return; do not remove either bond, weaken platform protection, change drivers or intercept the real radio.

## Proposed supervised matrix

Only perform physical trials after approval for the exact bench, actions and recovery; this document does not authorize them. Establish matched phone, accessory, Windows model/adapter/firmware and operating system, starting audio and power conditions. Use one observer at the Windows host and phone, or an appropriately consented synchronized method with equivalent confidence. Use benign test audio and no microphone recording. Store the redacted dated evidence and procedure details through the approved review process, not in this ledger.

| Series | Three predeclared consecutive attempts |
| --- | --- |
| `closed_cold_boot`, `open_cold_boot` | Confirm a full shutdown/boot rather than infer it from power-button behavior; app-closed stock control versus the reviewed candidate with its intended startup behavior. |
| `closed_restart`, `open_restart` | Confirm an actual normal OS restart and session readiness, independently confirm app absent/present. |
| `closed_wake`, `open_wake` | Confirm sleep/resume and the relevant candidate or control mode; an idle screen is not proof of sleep. |

For each attempt, establish the verified baseline that both bonds exist, the phone actually plays in the AirPods and Windows is quiet. Start the relative clock at the approved power transition and observe the actual transition plus playback continuously. Confirm readiness and the intended app mode. Continue without a Windows playback/route request for **at least 30 seconds from readiness**; this is a proposed observation window, not a comprehensive absence-of-theft guarantee. Then deliberately request Windows playback/route by the supported native action, verify actual audible Windows output and native return to the phone, and re-check both bonds. Record any pre-intent audio interruption, unexpected Windows sound, or phone pause even when the subsequent recovery succeeds. The reducer does not infer a Windows-caused steal from a pause alone. If a necessary observation cannot be verified or the test cannot finish, record failure/interruption/unknown instead of treating the attempt as a successful negative observation.

## Record and run

The input schema contains only fixed lane keys, origin/status enums, bounded integer relative times, booleans and null. It accepts no owner names, paths, raw captures, Bluetooth addresses, account information or free-form notes. Keep supporting review receipts separately. Generate the empty unrun template with:

```sh
python docs/research/experiments/tools/lifecycle_startup.py --template
python -m unittest discover -s docs/research/experiments/tools -p test_lifecycle_startup.py
```

With a separately prepared redacted JSON ledger, send its UTF-8 bytes to the tool's standard input, for example:

```sh
python docs/research/experiments/tools/lifecycle_startup.py --review < lifecycle-ledger.json
```

Use the full option names. The reviewer takes no filename argument and reports invalid arguments without echoing their contents. Never put private data on the command line; the shell may retain it.

Each series fixes three ordered slots and records only its contiguous attempted prefix. `origin` is `not_run`, `synthetic` or `physical`. `scope_reviewed` attests an independent review of the actual scope and observations; `matched_conditions_reviewed` attests review of the paired control/candidate conditions. Use null for missing or unobserved values, not false or zero. `status: complete` means the intended observation window completed, even when expected behavior failed; `failed` and `interrupted` remain in the denominator. The start-relative observation end `end_ms` is bounded to ten minutes; larger or interrupted trials must retain their incomplete result and be explained separately.

Every attempted row contains the following fields:

- `index`, `status`, `end_ms`; `ready_ms` anchors post-ready observation.
- `app_mode_verified`, `power_transition_verified`, `both_bonds_initially_present`, `initial_phone_audible_windows_quiet` are independent setup observations.
- `phone_continuous_before_request`, `windows_audio_absent_before_request`, `phone_pause_before_request` describe actual pre-intent observations, not connection state or commanded effects. A positive continuity/absence flag must cover the entire pre-intent period. The last flag is false for observed no pause; null for an unobserved pause state.
- `explicit_request_ms` and `explicit_windows_user_request_verified`, `windows_audible_ms` and `windows_manual_audible`, `native_return_request_ms` and `native_return_request_verified`, `phone_restored_ms` and `native_return_audible` couple each timestamp to its own independently positive observation; the event chain is chronological and no recorded time can exceed the observation end. Unconfirmed events remain null, even if a command was issued.
- `both_bonds_preserved` requires a subsequent verification without repairing either bond.

A qualified row requires a complete attempt, an observed minimum idle window, all positive flags and observed no phone pause. The report retains every failed, interrupted, unrun and nonqualifying slot; its pre-intent violation indices are observed symptoms given a verified setup, not proof of cause. For every recorded nonqualifying attempt, `nonqualifying_reasons` lists its index and status, missing time fields, unknown flags (null), explicitly negative flags (including an observed phone pause), and whether the post-ready idle window was sufficient, insufficient or unknown. These are fixed labels, not raw timestamps, and describe evidence gaps separately from observed failures. Unrun slots have no attempt reasons. Even a completely qualifying synthetic ledger cannot become a physical candidate. Only a complete, independently reviewed, matched, claimed-physical record passing all six lanes is a **structural review candidate**; this conservative condition does not hide a failed stock control or infer an experimentally justified policy from it. The tool cannot verify whether observations, matching, consent or review actually occurred. Exit zero merely means valid input structure, and all reports have `release_status: HOLD` and `manual_review_required: true`.

This does not test case events, single-earbud transitions, third hosts, calls, notifications, automatic handoff, native iPhone notice and Undo, actual route-audibility or duplex. It does not replace the [handoff timing ledger](exp-010-handoff-timing-ledger.md) or [release evidence intake](exp-009-release-evidence.md), close #31 or #37, authorize a physical run, or support a stable release. Codex materially assisted the independently authored tool and synthetic tests; no proprietary implementation, private capture or external library was imported.
