# Switching, arbitration and Undo

UPSTREAM behaviour traces. podsd takes ownership optimistically, sends control/peer activity/UI messages, enables A2DP and resumes applications. Its recorded state changes before acknowledgement. Loss pauses local playback and delays reacquisition. LibrePods recognises peer strings and heuristically identifies an iPhone by name. A peer can receive an object without iOS displaying anything. The iOS internal trigger (accessory event, host message, inference or combination) remains UNKNOWN. [switching.rs L294–347](https://github.com/madeitdisfar/podsd/blob/acf5fcea751cf017ed991cc70ddcdc8b0d555ed0/src/switching.rs#L294-L347) · [switching.rs L369–447](https://github.com/madeitdisfar/podsd/blob/acf5fcea751cf017ed991cc70ddcdc8b0d555ed0/src/switching.rs#L369-L447) · [AACPManager.kt L523–558](https://github.com/librepods-org/librepods/blob/89356c08cea3db0b6b54792d9329d09a87cc85fa/android/app/src/main/java/me/kavishdevar/librepods/bluetooth/AACPManager.kt#L523-L558) · [AirPodsService.kt L937–987](https://github.com/librepods-org/librepods/blob/89356c08cea3db0b6b54792d9329d09a87cc85fa/android/app/src/main/java/me/kavishdevar/librepods/services/AirPodsService.kt#L937-L987)

```mermaid
sequenceDiagram
    participant H as Local host (podsd)
    participant B as AirPods
    participant P as iPhone
    H->>H: Local playback decision, optimistic state
    H->>B: Ownership control, peer media and UI request
    H->>H: Enable playback profile and resume
    B-->>H: Source or ownership report if received
    Note over B,P: Delivery and native banner need separate observation
    opt Native move-back action visible
        P->>P: User taps action
        Note over B,H: Observe reverse signal and actual audible destination
        H->>H: Pause, suppress automatic reclaim
    end
```

| Evidence | What it establishes | What remains unknown |
|---|---|---|
| LibrePods historical merged [#202](https://github.com/librepods-org/librepods/pull/202) | Author reported Apple-side reverse prompt, naming and connection-order dependencies. | Correct Windows name, notification/action on current iOS, effect under normal identity. |
| podsd Pro 3 observations | Route moved without expected notice. UI request is insufficient in this configuration. [README.md L243–283](https://github.com/madeitdisfar/podsd/blob/acf5fcea751cf017ed991cc70ddcdc8b0d555ed0/README.md#L243-L283) | Which precondition caused suppression. |
| EarPort Pro 2 + iPhone | Owner reports switching scenarios; implementation treats same-source media→call specially and delays reclamation. [README.md L275–302](https://github.com/Anoryth/earport/blob/aecd3bc056a8d5609e28ee6acfdbd2f1563b6162/README.md#L275-L302) · [handoff.c L160–213](https://github.com/Anoryth/earport/blob/aecd3bc056a8d5609e28ee6acfdbd2f1563b6162/daemon/src/handoff.c#L160-L213) | Exact native Discord vs phone priority, sensory parity or successful Undo. |
| LibrePods proposed [#949](https://github.com/librepods-org/librepods/pull/949), [#782](https://github.com/librepods-org/librepods/issues/782) | Author reports 104 minutes dual-host and 5/5 joins with Pro 3 on 9B47, modified Pixel and Mac. Distinguishes HFP closure from ACL loss. | Same firmware with A3439, unmodified Windows identity and iPhone. Timer/regression cause across models unresolved. |
| Apple switching documentation | Apple describes active-conversation protection and per-host automatic/last-connected preference. Some move-back instructions specifically concern cars/speakers. [Apple, Switch automatically](https://support.apple.com/en-us/104988) | No blanket priority rule for two cross-platform calls. |

The [strict v1.0 parity research refresh](strict-parity.md#native-iphone-notice-and-return-32) distinguishes the iOS 27 AirPods-native return notice from car/speaker routing, and records the newer #979 upstream caveats. Native iPhone notice and functional return now remain mandatory release gates.

## Proposed policy and falsifiers

```mermaid
stateDiagram-v2
    [*] --> Observe: Pair or resume
    Observe --> ClaimPending: Fresh local user intent and policy permits
    ClaimPending --> Local: Fresh report and audible confirmation in test
    ClaimPending --> Observe: Timeout or ambiguous peer state
    Local --> Protected: Active local conversation
    Protected --> Local: Conversation ends and route still current
    Local --> ManualHold: User moves back
    Protected --> ManualHold: User explicitly selects other route
    ManualHold --> Observe: New explicit user choice
```

Persist host preference (automatic, last connected, or manual). On wake, sample actual render/capture progress before applying it. Cold attach, ear insertion, silent keepalive and remote Spotify Playing are insufficient intent. A Windows toast should offer one reversal bound to the specific transfer generation. Ignore expired clicks and release suppression only for fresh explicit intent. A native iOS tap must restore audible sound and hold at 3 and 30 seconds with PC media still open. Record manual reconnect separately. EarPort reorders the TiPi list around current playback; ranking a preferred host does not settle conflicting calls. [tipi.c L197–331](https://github.com/Anoryth/earport/blob/aecd3bc056a8d5609e28ee6acfdbd2f1563b6162/daemon/src/tipi.c#L197-L331) · [LowLatencyKeepAlive.cs L7–56](https://github.com/FPNDev/wpods/blob/30dc36db1c45aa4dbdfea1dbe67354eba6bac6ef/src/WPods/Audio/LowLatencyKeepAlive.cs#L7-L56)

INFERRED race to test: podsd arms a reclaim window on reconnect/insertion. A reversed transfer sets a manual-only latch but does not clear all reclaim timing state. Permute reverse/loss/reinsert during that window and observe whether forced recovery reclaims the route. Likewise test lost acknowledgement, duplicate reverse, service restart, last-connected preference and third-host arrival. [switching.rs L239–305](https://github.com/madeitdisfar/podsd/blob/acf5fcea751cf017ed991cc70ddcdc8b0d555ed0/src/switching.rs#L239-L305) · [switching.rs L357–426](https://github.com/madeitdisfar/podsd/blob/acf5fcea751cf017ed991cc70ddcdc8b0d555ed0/src/switching.rs#L357-L426)

| Discord active on PC | Proposed decision | Evidence to collect with consenting participants |
|---|---|---|
| iPhone rings | Protect current conversation. Ring state may be invisible locally. | Separate alert, route, uplink and downlink at each end. Repeat muted Discord. |
| Reject or let ring expire | Maintain previous ownership. | Confirm no gap or phantom transfer after ringtone ends. |
| Accept on phone | Respect explicit action. Do not have the PC repeatedly request ownership. | Record chosen route, both call participants' intelligibility and UI on both hosts. |
| Phone call ends | Restore only if Discord remains active, previous route was PC, policy permits and there was no intervening manual override. | Test Discord still active, already ended and manually moved; count double switches. |
| New desktop call while iPhone call active | Protect known or ambiguous remote conversation; offer manual selection. | Repeat reverse order, headset removed/reinserted, PC startup and app notification. |

The [EXP-008 passive Windows observer and shadow replay](../experiments/exp-008-audio-intent-shadow.md) specifies supported observation boundaries and conservative synthetic state/call/return guards. It is not a native implementation or accepted architecture; remote call truth, real handoff and timing remain unproven.

No published measurement here establishes macOS timing or arbitration for this exact matrix. Keep outcome, inferred intent, local state and user preference as separate columns.
