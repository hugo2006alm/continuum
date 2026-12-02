# EXP-006 — Manual routing and recovery, 2026-12-02

## Bench

Same laptop, driver and iPhone as [EXP-001](exp-001-stock-bluetooth-2026-12-02.md). The right AirPod was used after the [EXP-005 startup trials](exp-005-shutdown-2026-12-02.md).

## Trial 1 — Recover iPhone audio during Windows playback

- **Initial condition.** The owner heard the Windows video in the right AirPod. The iPhone music was paused.
- **Windows observation, 2026-12-02 18:24:08 UTC.** Present audio PnP endpoints: 3 AirPods, 1 Realtek. Matching AirPods companion app processes: 0.
- **Procedure and expectation.** Leave the video playing. Explicitly select AirPods in the iPhone's audio output picker, then resume the iPhone track. Check the audible route of both sources immediately and after 30 seconds. Expect iPhone audio to be audible in the AirPod after selection. Observe whether Windows reacquires the route. Record any other intervention separately.

- **Owner observation after selection.** The AirPod switched to the iPhone. The iPhone track remained paused until a manual play action. The Windows video continued on the laptop speakers without a reported Windows output selection.
- **Windows observation, 2026-12-02 18:26:10 UTC.** Present audio PnP endpoints: 0 AirPods, 1 Realtek. Matching AirPods companion app processes: 0. This snapshot is consistent with the reported reroute and does not prove a physical Bluetooth link state.

- **Outcome.** The owner confirmed iPhone music remained audible in the right AirPod over the 30-second observation window while the Windows video remained on the laptop speakers. Windows did not audibly reacquire the AirPod in that window.

## Trial 2 — Recover Windows audio during iPhone playback

- **Initial condition.** Keep the iPhone track audible in the right AirPod and the Windows video playing on the laptop speakers.
- **Procedure and expectation.** Manually connect the AirPods in Windows Bluetooth settings if needed, and select them as the Windows audio output if needed. Observe whether Windows video becomes audible in the right AirPod and stays there for 30 seconds. Record the action required and whether iPhone playback pauses, falls back to its speaker or remains audible in the AirPod.

- **Owner observation after manual connection.** iPhone playback paused when the AirPods connected to Windows. The owner clarified that Windows had no media playing at the moment of connection. The owner then started Windows playback and heard it in the right AirPod. This differs from the planned simultaneous playback precondition.
- **Windows observation, 2026-12-02 18:28:59 UTC.** Present audio PnP endpoints: 3 AirPods, 1 Realtek. Matching AirPods companion app processes: 0.
- **Outcome.** The manual Windows connection was followed by audible playback in the right AirPod. The owner confirmed that the Windows video remained audible in the right AirPod for 30 seconds with the iPhone track paused.

## Result

Manual routing restored audible playback in both directions and persisted for 30 seconds in each trial. The action in iPhone was output selection followed by manual play, while Windows video fell back to the laptop speakers. Connecting from Windows paused the active iPhone track before Windows playback began. The reverse trial therefore covered a manual connection while Windows was idle, with Windows media started afterward. Continuous Bluetooth link activity and simultaneous physical links were not measured.
