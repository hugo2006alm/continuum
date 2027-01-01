# EXP-008 — Passive Windows audio intent and shadow arbitration

**Prepared and replayed offline, 2026-12-23.** Research and a falsifiable,
transport-independent policy experiment for [#28](https://github.com/hugo2006alm/continuum/issues/28),
[#29](https://github.com/hugo2006alm/continuum/issues/29),
[#30](https://github.com/hugo2006alm/continuum/issues/30),
[#31](https://github.com/hugo2006alm/continuum/issues/31) and related fault cases
in [#36](https://github.com/hugo2006alm/continuum/issues/36). Base: signed
`9a9cfed0c7a8cc391b9102efd9935cfce511b164`. This is a proposed experiment,
not an ADR, a production observer, a switch implementation, or physical
acceptance. The stock observations remain authoritative:
[EXP-002](exp-002-observability-2026-12-02.md),
[EXP-003](exp-003-incoming-call-2026-12-02.md),
[EXP-005](exp-005-shutdown-2026-12-02.md) and
[EXP-006](exp-006-manual-routing-2026-12-02.md). No hardware, accounts, driver,
privacy settings, routes, streams or services were accessed or changed.

## 1. What a passive Windows observer can and cannot distinguish

**OFFICIAL contracts** below were checked against Microsoft documentation on
2026-12-23. The proposed classifications are **INFERRED** and require
calibration, especially on the target Windows 11 / A3439 bench.

| Observation layer | Proposed read-only interface and interpretation | Explicit limitation |
|---|---|---|
| Endpoint presence, route changes, local identity | `IMMDeviceEnumerator::EnumAudioEndpoints` for render and capture; obtain role-specific default endpoints (Console, Multimedia and Communications). Subscribe to `IMMNotificationClient`; on device add/remove/state/default changes re-enumerate the endpoint set. IDs from `IMMDevice::GetId` are opaque. `PKEY_Device_ContainerId` can group PnP functions; the documented StableId on supported 24H2+ endpoints can help re-resolve them across driver/OS changes, but may be unavailable or change. [Endpoint IDs](https://learn.microsoft.com/en-us/windows/win32/coreaudio/endpoint-id-strings) · [Device properties](https://learn.microsoft.com/en-us/windows/win32/coreaudio/device-properties) · [StableId](https://learn.microsoft.com/en-us/windows/win32/coreaudio/pkey-audioendpoint-stableid) · [Notifications](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nn-mmdeviceapi-immnotificationclient) | Same friendly name is not same device. A default is not an active app route; a paired device, PnP state, matching container or stable ID is not a physical connection or an audible output. Revalidate exact endpoint, direction, current identity and generation before applying any policy. Never guess based on a display name. |
| Existing render/capture sessions | Activate `IAudioSessionManager2` on each relevant endpoint, enumerate and subscribe to existing/new sessions; inspect `GetState`, session-instance identifier and `OnStateChanged`/disconnect. Active means running stream activity, not audible samples; capture sessions are a distinct direction. [Session manager](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nn-audiopolicy-iaudiosessionmanager2) · [Session state](https://learn.microsoft.com/en-us/windows/win32/api/audiosessiontypes/ne-audiosessiontypes-audiosessionstate) · [Session instance ID](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessioncontrol2-getsessioninstanceidentifier) | A silent video player, capture preview, muted call, paused app with open stream, or helper process can all be misleading. A session crossing several processes can return a successful but nonunique creator PID (`AUDCLNT_S_NO_SINGLE_PROCESS`). Never key by PID alone, friendly name or display metadata. [Process ID](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessioncontrol2-getprocessid) |
| System alerts, silence and levels | `IsSystemSoundsSession` distinguishes the OS system-sounds session. Read an existing session/endpoint mute and level where supported; optionally sample endpoint `IAudioMeterInformation` (render only during the approved observer trial) and hardware-meter availability. [System sounds](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessioncontrol2-issystemsoundssession) · [Session volume](https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nn-audioclient-isimpleaudiovolume) · [Endpoint mute](https://learn.microsoft.com/en-us/windows/win32/api/endpointvolume/nf-endpointvolume-iaudioendpointvolume-getmute) | Third-party alerts may be in ordinary app sessions. Endpoint peaks aggregate signal before endpoint volume and refer to an earlier device period. Software metering can report zero in exclusive mode; zero is inconclusive without calibrated coverage. Aggregate activity does not attribute samples to a session, prove a user action, or prove that anything reached an earbud. [Meter semantics](https://learn.microsoft.com/en-us/windows/win32/coreaudio/peak-meters) · [Peak timing](https://learn.microsoft.com/en-us/windows/win32/api/endpointvolume/nf-endpointvolume-iaudiometerinformation-getpeakvalue). Do not rely on an undocumented per-session meter interface. Retrieve an existing session's mute, not a new empty session with a guessed GUID. |
| Communications hints | Existing capture/render sessions plus local communication duck notifications can protect an ambiguous interval. `RegisterDuckNotification(NULL, ...)` is documented for observing notifications without changing the app's streams; it is a hint from default communications-device activity. `AudioStateMonitor` exposes OS-imposed sound-level changes, not signal amplitude. An application can categorize its *own* stream with `AudioCategory_Communications`. [Duck registration](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessionmanager2-registerducknotification) · [Duck events](https://learn.microsoft.com/en-us/windows/win32/coreaudio/handling-audio-ducking-events-from-communication-devices) · [Audio state monitoring](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/detect-and-respond-to-audio-state-changes) · [Communications format capabilities](https://learn.microsoft.com/en-us/windows/win32/coreaudio/communications-audio-format-capabilities) | Capture activity can be recording, testing a mic, chat or a call. A call may mute, use push-to-talk, move to another endpoint or use another category. Absence of a duck or mic event does not rule it out; no cross-process guarantee that the stream's category is readable here. Silence is not a call end. No call truth for the iPhone from Windows sessions or ducking. |
| Media transport controls | GSMTC playback status is useful as a corroborating or contradictory hint, not an admission source. [Playback information](https://learn.microsoft.com/en-us/uwp/api/windows.media.control.globalsystemmediatransportcontrolssession.getplaybackinfo) | Spotify Connect may be playing on another device. Apps need not expose media state. Do not query titles/artist/track data for arbitration. |
| Remote ownership / call / return | A future authenticated, generation-correlated accessory status path may contribute to inference only after Gate B/C and separate physical tests justify the exact semantics. Keep local endpoint, protocol report, native UI and actually audible route separate. | No documented stock Windows API found that establishes remote iPhone call state, native notice or successful Undo. Unknown means unknown. A timeout, empty peer list, ACL, protocol acknowledgement or silence cannot fill this gap. |

The distinction is important: even a genuinely positive Windows render peak
and a foreground player do **not** jointly prove the user's intent or safe
remote ownership. If another session is active, aggregate peaks cannot
attribute them; if only one session is seen, enumeration coverage can still
be incomplete. A third-party notification in a long-lived media session is a
real counterexample. There is no proposed global click/keylogger, foreground
title inspection, app-name allowlist, exclusive-mode probe or system-wide
audio capture. Prefer an explicit action within Continuum or an opt-in
application integration with reliable intent provenance. A general automatic
media-start inference is a research question: calibrate it using labeled
deliberate starts vs. alerts and report false positives/negatives. Until then,
that inferred signal is disabled. Neither it nor a direct request authorizes
taking audio from a known or ambiguous conversation.

## 2. Observer lifecycle and evidence normalisation

- Separate the native observer from the pure policy and any future approved
  transport. Use an MTA worker (not the UI STA). For each endpoint register
  new-session notifications, obtain the initial enumerator and call
  `GetCount` before expecting notifications, then merge enumerated sessions
  and callbacks by endpoint, instance and lifetime. Keep counted references
  until disposed; never depend on that initial enumeration as complete.
  [Registration contract](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessionmanager2-registersessionnotification) ·
  [Enumerator limitations](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nf-audiopolicy-iaudiosessionmanager2-getsessionenumerator).
- Endpoint callbacks and session events enqueue a bounded, timestamped
  observation/invalidation and return promptly. Follow documented COM
  apartment and reference lifetime rules, including proper marshalling as
  needed. Do not block, change callback registration or dispose final
  references inside a callback. Serialize reconciliation on one consumer;
  subscribe before establishing the final baseline, reconcile creation
  notifications during enumeration, and re-read on invalidation. An
  overflow/lost callback, service restart, contradictory duplicate, endpoint
  migration or failed HRESULT creates an unknown interval, not an idle state.
  [Session event interface](https://learn.microsoft.com/en-us/windows/win32/api/audiopolicy/nn-audiopolicy-iaudiosessionevents) ·
  [MMDevice callback contract](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nn-mmdeviceapi-immnotificationclient).
- Use monotonic timestamps (QPC or equivalent including suspend), a per-observer
  generation, bounded sequence counters and one complete reconciled frame. QPC
  time includes sleep; still process lifecycle invalidation explicitly and
  never interpret callback delivery time after resume as event time.
  [QPC behavior](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps).
  Timestamp each source observation independently; the frame's `oldest` is
  the oldest material evidence, not the UI refresh time. A fresh render
  sample cannot freshen stale call/remote/route state. Never fabricate
  consecutive frames or re-stamp cached accessory events. Generation changes
  on service restart, suspend/resume, new endpoint/adapter binding, radio,
  pairing/link change and untrusted input loss; reject queued old-generation
  events rather than letting them clear safety state.
- Derive ephemeral integer aliases in memory for the observation generation;
  session identifiers and endpoint IDs remain local and unlogged. Do not
  conflate PID reuse, same session identifier with different instances,
  multiple endpoints, inactive/expired sessions, muted/ducked/exclusive
  streams or a changing route. Probe coverage separately; unsupported or
  ambiguous activity stays unknown. No observer call to create an audio
  client, initialize/start a stream, set volume/default route, select device,
  set ducking preference, inject media keys, initiate discovery or reconnect.
- No positive capture activation is needed for the passive observer. It
  observes existing capture session states only, scoped to approved test
  endpoints. Do not sample microphone levels or record PCM by default.
  Opening an AirPods hands-free capture stream or a local communications
  render stream can itself choose HFP and disrupt stereo; a diagnostic must
  not create the behavior it claims to observe. [Windows Classic audio](https://learn.microsoft.com/en-us/windows-hardware/drivers/bluetooth/bluetooth-classic-audio).

## 3. Shadow policy, not production switches

The independent Python experiment is [audio_intent_shadow.py](tools/audio_intent_shadow.py)
with [test_audio_intent_shadow.py](tools/test_audio_intent_shadow.py).
It consumes only synthetic, typed, complete observations. No device,
Windows API, transport, permission, third-party code or library is imported.
An oracle in the replay supplies hypothetical evidence that is **not**
implemented by Windows today: verified audible owner, two fresh call states,
a proven fresh intent, approved authenticated session and directional
control gates. The single boolean `gates` in the fixture is shorthand for
all these separately proven prerequisites, not an implementable promise.

`Call` distinguishes CLEAR, ACTIVE, POSSIBLE and UNKNOWN separately per
host. A muted active call is still ACTIVE. Missing state is UNKNOWN, never
CLEAR; capture activity or communications alerts alone are POSSIBLE at best.
A proven idle/ordinary media session can remain CLEAR only when the relevant
call observer has documented coverage. A normal OS route/readout and unknown
remote call status are insufficient. Render hints separate system/alert,
active-silent, unattributed signal and verified media. The fixture
`VERIFIED_MEDIA` is a validated attribution to the current local source,
not the sound currently in the AirPods.

| State / input | Replay policy |
|---|---|
| Startup, resume, reconnect, service or adapter change | Establish a fresh baseline; retire any old intent. No command on initial active session, connection, ear insertion or timer. If observation continuity broke, conservatively retain/enter manual hold until a fresh explicit action. Startup before Continuum starts is an OS behavior problem, not fixed by this reducer. |
| Deliberate new media / explicit user input | AUTO accepts a fresh calibrated-media token only when that behavior has been proven; an explicit-media token requires a fresh deliberate authorized input and matched local render. In LAST_CONNECTED or MANUAL only a direct explicit route selection is modeled. No auto route from startup or a status label. |
| Current source and timing | Only PC/phone known owner, fresh complete call states both CLEAR, gate proven, current render/intent binding unchanged. Replay media dwell of 600 ms over no gaps larger than 250 ms, age at most 250 ms, request at most 2 s old. Timings are falsifiable placeholder values, not Apple or Windows measured defaults. Short notifications should never become eligible just because duration exceeds the dwell; explicit provenance is separate. |
| Offer and arbitration | One shadow candidate per monotonically increasing intent token per generation. No real command. Exact latest frame and candidate object, admission within 100 ms and freshness recheck; consume once. A new complete frame invalidates an unconsumed offer, even if benign. A real implementation needs a serialized state/transport compare-and-admit operation, bounded cancellation, and a fresh independent route observation. The replay's object identity is an in-process safety check, not IPC authentication. |
| Response / timeout | A response, even a successful one, does not update owner. Only a fresh independently correlated route observation after simulated admission completes that candidate. If the route changes uncorrelated, local demand vanishes, a newer request arrives, call is ambiguous, gates lapse, or the 2 s window from actual simulated admission (not proposal creation) expires, invalidate and enter hold. No automatic retry of uncertain operations. Native adapter must prevent late delivery where possible and measure any unavoidable race; replay cannot cancel a real packet. |
| Explicit manual choice / native return / another host | Explicit observed native return or other competing owner cancels pending offers, Undo and restore context, persists hold. No countdown reclaim. A strictly new explicit selection or deliberate explicit-media request can qualify, subject to safe call/gate proof; its action timestamp must postdate the latest observed hold, not merely carry a previously unseen token; hold clears only after a correlated route observation. Never block an explicit native Windows or iPhone route choice. The replay intentionally does not mediate active-call moves; use native user control and validate any future explicit, informed active-call handoff flow separately. |
| Windows Undo | Only a verified move different from prior owner creates an in-memory reversal token. Target/source/generation/confirmation correlation and short illustrative 8 s validity required; reject stale, duplicate or wrong-token clicks and preserve hold after actual reverse observation. This is hypothetical Windows UX, **not** iPhone native notice or Undo. |
| Incoming/rejected/muted/ended call | Ring or silent/muted call cannot itself claim or clear a route. Protect known or possibly active call, including overlap. After either call was non-clear or a gate/known-owner proof was absent, a new claim requires an action timestamp after the first observed safe frame. An intent queued during the protected period is not deferred for replay after recovery; a separately correlated media-restoration intent can still qualify after a verified call end. Native user can explicitly accept a call and move it. Hypothetical restoration of prior PC **media only** requires independent proof that the phone transfer was for an accepted call, matching phone-call token, same prior local media/session still relevant, explicit verified end, no competing owner/manual selection/new call/gap, both call states CLEAR and fresh local demand. A new restore intent must follow the end event. Idle, unknown, alert or unattributed render evidence retires the restoration context even if the previous media identifier remains unchanged; active-silent observations can retain context for that same media but cannot authorize a restore without subsequent fresh verified demand. No restore from absence of signal or generic unduck. An interrupted or still-active local Discord call needs its own correlated resume/arbitration evidence and is not solved by this media fixture. Do not issue Play to another application or resume an app whose state changed. |

**Unresolved native execution fence (mandatory future safety property).**
The shadow reducer's `_hold`/invalidation discards its *simulated permission
and correlation* for an in-flight replay. There is no actual native command
in this experiment. That is not definitive settlement of an operation and
does not establish late-command exclusion. A real adapter needs a separate
execution fence that survives policy cancellation, manual Undo, lost
authorization, timeout, suspend, generation change, service/driver restart
and process crash recovery. While a previously admitted command may still
take effect, do not admit any new command (including a fresh explicit route
selection or Undo through Continuum) or advertise a currently actionable
target. Retain the exact already-admitted operation until independently
observed definitive settlement or verified safe transport teardown that
prevents late delivery. A timeout, discarded reply, lost handle, uncertainty
about admission, caller cancellation or a newly observed generation does not
by itself prove that boundary. Quarantine the control route if it cannot be
established; native OS/iPhone manual selection remains under the user's
control, not mediated or blocked by Continuum. Never retry an uncertain
operation on reconnect or automatically clear this fence on reboot without
evidence. The simulation tests cannot validate this native execution
property; adversarial late-action and restart tests on the approved actual
transport are required before any real command path is enabled.

Executable model scope: left/right acoustic quality, microphone identity,
native iPhone banners, remote call truth, AACP commands, physical timing,
adaptive debounce, real concurrency and process crash persistence are
unimplemented. The model's constructor defaults to hold for unknown/crash
recovery; future implementation must persist the actual user preference and
hold outside the transport, but never pending actions or stale Undo. Native
preference is separate from route ownership; the policy must not promise
Apple-identical timing until measured. Keep this experiment outside all
production entry points until the architecture and native evidence exist.

## 4. Privacy-preserving native validation plan (not run)

Stage these only in an explicitly authorized disposable Windows fixture.
Do not use the owner's active desktop, normal browser/media sessions or
private call history. No new driver, device trust, pairing, OS feature or
privacy-setting change without its separately authorized test scope.

1. **Negative isolated test.** If Windows Sandbox is already available on a
   consented test host, disable host microphone/video redirection, networking,
   clipboard and printer redirection; enable Protected Client. Use only a
   dedicated read-only mapped fixture directory if needed. The official
   [Windows Sandbox configuration](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file)
   notes that audio input redirection is enabled by default, so explicit
   disabling matters. Verify by in-guest device/permission checks that no host
   mic is accessible. An unavailable capture device/permission must yield
   UNKNOWN, without opening a stream. This is a negative test, not successful
   capture. Do not enable the Sandbox feature or change host policies just for
   this experiment without authorization.
2. **Positive local render calibration.** On an isolated Windows VM/test
   machine with a known disposable virtual output that cannot reach the
   user's AirPods, a controlled fixture application emits generated,
   nonpersonal distinguishable test tones or silence. Mark exact fixture
   actions and expected submitted frames. A bounded read-only observer
   session lists endpoint/session states, mute and optional peak bands.
   Compare onsets with labeled ground truth. If stronger render correlation
   is needed, Microsoft documents [process-scoped loopback](https://learn.microsoft.com/en-us/samples/microsoft/windows-classic-samples/applicationloopbackaudio-sample/)
   on build 20348+; use include-target-process-tree only for the fresh
   known fixture process and verify its lifetime/no foreign children. This
   is render, not microphone. Do not use global or exclusion loopback.
   Do not copy the Microsoft sample's WAV writer: calculate tone-presence
   and counts in transient memory then discard buffers, never export raw
   frames. No arbitrary existing user process is a permitted target.
3. **Positive capture-session control.** In a separate disposable Windows VM
   or test host with a pre-existing, verified isolated virtual/test capture
   endpoint fed only generated nonpersonal stimulus (no host mic, no
   process passthrough), start/stop one known fixture capture stream with
   ordinary documented WASAPI calls. Test open-idle, active, muted and
   close. Observer must not initialize its own stream; fixture may discard
   read buffers immediately in memory. An independent fixture marker is
   truth for its test calls. Use loaded endpoint and consent controls as
   provided by OS; no bypass of microphone consent. If such a fixture is
   unavailable, leave positive capture control blocked rather than use a
   live private mic. This synthetic endpoint test does **not** identify an
   AirPods microphone or its transport/duplex quality. [WASAPI capture lifecycle](https://learn.microsoft.com/en-us/windows/win32/coreaudio/capturing-a-stream)
   · [Activation and consent](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nf-mmdeviceapi-activateaudiointerfaceasync).
4. **Compare negatives and races.** Test no streams; player Playing while
   no local render (including authorized Spotify Connect control with test
   media); muted session, endpoint mute, default vs explicitly routed
   endpoint, simultaneous system/ordinary-app notification and media,
   start-stop under the debounce, prolonged third-party alert, one app
   rendering and another silent, ambiguous multi-process group, duplicate
   same-name endpoints, session A→B→A, render/capture independently,
   microphone preview vs accepted/muted/ended controlled VoIP, device
   change, audio-service exit/restart in disposable fixture, queue overflow
   and suspend/resume. Do not collect private app identities or raw audio.
   Count false intent classifications as well as false negatives, timing
   uncertainty, observation gaps and any unwanted route changes. Disallow
   automated switches throughout this observer-only test.
5. **Actual hardware tests only after #20–25 and approved transport.**
   Complete the existing EXP-003, EXP-005 and EXP-006 matrices on actual
   authorized paired devices, one/two buds, awake/sleep/fast-start/full
   shutdown, case, competing host and active Discord vs phone. Use
   distinguishable controlled signals, consented participants or synthetic
   call test fixture, measured audible destination, call intelligibility and
   native UI separately. Compare the shadow event-derived decision and the
   actual route, never report the former as the latter. For a missed/unknown
   remote call or return, stop the automatic experiment, keep native manual
   recovery available, and investigate uncertainty. Test native iPhone
   notice and functional Undo at 3 and 30 seconds; actual simultaneous stereo
   and AirPods mic remain separate mandatory gates under
   [strict parity](../phase-1a/strict-parity.md).

Default records: run/trial number, relative monotonic timing, ephemeral
endpoint/session aliases, direction, abstract state/class, error category and
outcome counts. Raw OS endpoint IDs, account identifiers, app executable
paths/titles, phone/peer identifiers, speech/activity recordings, all PCM and
unnecessary granular capture levels stay out of artifacts. Bounded ephemeral
observer data and memory are discarded when the agreed trial ends. Keep only
approved redacted summaries after reviewing for identifiers. Define trial
retention and consent before starting. Never use global loopback or capture
an unattended microphone. Any unintended host audio access, unexpected
profile/route changes, unclear target or private input terminates the trial.

## 5. Reproducible offline validation and unresolved work

From the repository root, no dependencies beyond Python:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s docs/research/experiments/tools -p test_audio_intent_shadow.py -v
```

The test suite checks fresh vs stale/broken frame provenance, single-consumer
admission, response vs route confirmation, synthetic phone-call transfer and
end, manual return, queued callbacks, sleep/reconnect generation, old tokens,
expiry, process-restart assumption and uncertainty. It exercises a grid of
4,608 combinations of owner, both call states, render class, preference,
gate and hold; only the fully qualifying automatic scenario can emit one
proposal. It also permutes 24 sequences of return, call, response and
confirmation. These are bounded synthetic assertions, not a proof of
arbitrary interleavings or real device behavior.

Remaining blockers: no native observer implementation or fixture run; no
transport decision until physical calibration; no real source supporting
verified general-purpose media intent, iPhone call/ownership or native
return semantics; no validated active-call restoration, actual bidirectional
handoff, acoustic/capture quality or native iPhone banner/Undo. The startup
interruption reported in EXP-005 can occur before an application starts, so
preventing it requires a measured native behavior solution, not only a
policy timer. No #28–31 or #36 acceptance criterion is claimed complete.
No production behavior or release scope is changed.

The text and synthetic reducer/tests are independently authored with material
Codex assistance under GPL-3.0-only. Public official API documents are
paraphrased and linked; no upstream code, driver, assets, private evidence
or third-party fixtures were copied.
