# AirPods interoperability on Windows

The smallest discriminating test on the A3439 is an SDP and PnP service inventory under the laptop's ordinary Windows identity. A physical link, an advertised service, a usable channel and an accessory response are four separate findings. [EXP-007 procedure](../experiments/exp-007-aacp-transport.md) · [Transport comparison and driver distribution](windows.md)

## Stock behaviour on the RZ616 laptop

| Experiment | Measured result and limit |
|---|---|
| [EXP-001](../experiments/exp-001-stock-bluetooth-2026-12-02.md) | Four deliberate playback trials, no automatic transfer or native iPhone Undo. Windows counted zero present AirPods audio endpoints toward Windows and three toward iPhone. Physical link overlap unresolved. |
| [EXP-002](../experiments/exp-002-observability-2026-12-02.md) | Calibrated manual control detected Windows ACL connect/disconnect. No matching ACL event in the awake windows of the single forward probe. Sleep gap and iPhone leg unobserved. Founder closed the experiment. |
| [EXP-003](../experiments/exp-003-incoming-call-2026-12-02.md) | An accepted phone call required manual routing in the first trial. Discord quality was already poor before the incoming call in the second. Reject, mute and post-call restoration remain unmeasured. |
| [EXP-004](../experiments/exp-004-stereo-duplex-2026-12-02.md) | Left/right separation before recording, voice in the recording, quieter tones with lost separation during recording. File format does not identify radio codec or capture endpoint. |
| [EXP-005](../experiments/exp-005-shutdown-2026-12-02.md) | With iPhone music initially active, Fast Startup interrupted it before Windows video began. Do not equate startup takeover with deliberate handoff. |
| [EXP-006](../experiments/exp-006-manual-routing-2026-12-02.md) | Manual selection restored the audible route for 30 seconds in each direction. This supplies a recovery control for EXP-007. |

## Technical references

[Control protocol and uncertainty register](protocol.md) · [Physical topology](topology.md) · [Routing and call arbitration](switching.md) · [Account trust and Apple request drafts](trust.md) · [Audio transport and codec licensing](audio.md) · [Controller inventory](hardware.md) · [Upstream revisions and provenance](sources.md).

Evidence labels: **OFFICIAL** documented platform contract; **UPSTREAM** code or author-reported result; **OBSERVED** local measurements; **INFERRED** interpretation with premises; **UNKNOWN** insufficient evidence; **CONTRADICTED** competing evidence for a claim. Acceptance thresholds are proposals. Windows-only installation is mandatory. [Product requirements](../../../README.md) · [Tracking issue for pending decisions and experiments](https://github.com/hugo2006alm/continuum/issues/3)

## Shared glossary for event records

| Term | Evidence required to use it |
|---|---|
| Bond / account association | Persistent local pairing material / Apple Account relationship. Neither is a live connection. |
| ACL / L2CAP channel / PSM / CID | Controller link / logical channel on link / service selector / connection-scoped channel identifier. Use host alias and generation in records. |
| AAP or AACP / ATT | Upstream accessory control vocabulary / Attribute Protocol, including separate Classic ATT path in the inspected implementation. |
| TiPi list / Smart Routing relay | Upstream name for host priority list / structured peer-directed messages. A listed peer can be disconnected. |
| Primary bud / active source / ownership | Accessory-side bud role / reported host activity / control state. A reported owner can still be inaudible. |
| Claim sent / acknowledged / audible | Outgoing intent / fresh correlated incoming report / actual sound heard or measured on target. |
| Banner / Undo / manual recovery | Observed native UI / action on that UI restores previous audible destination and persists / separate action through Settings or endpoint picker. |
| A2DP / HFP / LE Audio | Classic media render / Classic telephony / isochronous LE audio. Distinguish profile, codec, PCM endpoint and actual over-air format. |
| AU / arrival jitter / clock drift | Encoded access unit / variation of observed arrival interval / long-term rate mismatch against independent clock. |
