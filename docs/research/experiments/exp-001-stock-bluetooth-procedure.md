# EXP-001 — Stock Bluetooth baseline

This procedure measures stock Windows–iPhone playback transitions using AirPods. [Issue #3](https://github.com/hugo2006alm/continuum/issues/3) tracks execution. The [feasibility report](../airpods-feasibility.md) records the bench and prior evidence.

## Preconditions

Record date, time zone, models, firmware, OS builds, adapter, driver, charging state and the iPhone's **Connect to This iPhone** preference. Verify the AirPods are paired with both hosts and worn. Record any unmet prerequisite and the action used to establish it. Leave drivers, Bluetooth identity, pairing and audio configuration intact once a trial starts. Use distinct known local test media on each host to identify the audible source. Use the same clips, volumes and wait windows across trials.

## Procedure

1. Start iPhone media and confirm that it is audible in the AirPods. Suspend the laptop with no intentional Windows playback. Reconfirm iPhone audio just before waking the laptop.
2. Wake the laptop without starting media. Observe for 30 seconds. Record whether iPhone media continued, paused, became silent or moved, and record each host's reported connection state and route.
3. Start the Windows clip without manually selecting an output. For 30 seconds, record which source was audible in the earbuds and whether either host's speakers played. Record interruptions, the Windows endpoint, and the exact native iPhone notice and action, if visible.
4. If iPhone offers a move-back action, tap it with the Windows player still open. Record where playback resumes and whether the route persists for 30 seconds. If the action is absent, mark Undo unavailable. Log manual recovery after the observation window as a separate transition.
5. For the reverse direction, establish audible Windows playback with iPhone idle and both hosts awake. Record any setup actions. Start the iPhone clip without manually selecting a route. Observe for 30 seconds, using the same evidence fields and testing iPhone Undo if offered. The awake reverse trial isolates deliberate playback from Windows resume.
6. Aim for three comparable trials in each direction. Reset only between trials and log changes. Count attempts, completed trials and failures, including failed setup. Preserve an unaltered stock failure before any recovery.

## Observation record

Use one row per transition. Take Windows snapshots before and after each action where practical and note when a snapshot missed the transition. Use a shared timing marker for latency measurements. If the clocks or markers are unaligned, record event order and leave precise latency unknown.

| Trial / direction / step | Time / action / expected behaviour | OS connection and endpoint observations | Actual audible source and destination / interruption | Visible notice / action / resulting route | Failure / uncertainty / recovery |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

In the dated report, distinguish OS observations from human observations, then state interpretations and hypotheses separately. Summarise whether a live link was demonstrated on each side, what the wearer heard, whether a native notice appeared, whether Undo persisted and whether recovery was needed. Bluetooth Connected alone is insufficient to demonstrate concurrent links. Endpoint selection and a player reporting Playing do not establish audible output. Publish redacted summaries.
