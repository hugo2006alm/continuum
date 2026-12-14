# EXP-007 B offline prototype

The deliverable is a C17 lifecycle core, two Windows diagnostics and a compile-only KMDF transport component. Gate B is blocked. The [dated evidence and test plan](../../docs/research/experiments/exp-007-b-offline-2026-12-04.md) explains the socket result, signing options and physical prerequisites. There is no loadable driver package in this experiment.

## Reproduce the offline build

Use an x64 MSVC developer command prompt with a Windows SDK. From the repository root, set the source directory, then change to an empty scratch directory so the compiler writes its outputs outside the repository.

```bat
set "SRC=%CD%\experiments\exp-007-b"
set "OUT=%TEMP%\continuum-exp007-%RANDOM%-%RANDOM%"
mkdir "%OUT%" && cd /d "%OUT%"
cl /nologo /std:c17 /W4 /WX /analyze "%SRC%\socket-probe.c" ws2_32.lib
cl /nologo /std:c17 /W4 /WX /analyze /Fe:replay.exe "%SRC%\replay.c" "%SRC%\trial.c"
cl /nologo /std:c17 /W4 /WX /analyze /Fe:client.exe "%SRC%\client.c" cfgmgr32.lib
.\socket-probe.exe
.\replay.exe
.\client.exe
```

The socket probe lists AF_BTH tuples, then creates and closes three local sockets. It accepts no address and contains no discovery, bind, connect, send or receive call. The replay program uses an injected clock, two synthetic file identities and synthetic lower completions. The client with no arguments prints usage before enumerating interfaces. Its explicit physical-trial option belongs to a separately approved test.

The portable replay also builds on Linux. From the repository root run the following in a POSIX shell.

```sh
out=$(mktemp -d)
cc -std=c17 -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined -g \
  experiments/exp-007-b/trial.c experiments/exp-007-b/replay.c -o "$out/replay"
"$out/replay"
```

Once an EWDK is separately approved and available, the proposed first compile is `msbuild "%SRC%\transport.vcxproj" /p:Configuration=Debug /p:Platform=x64 /p:RunCodeAnalysis=true /p:OutDir="%OUT%\lib\\" /p:IntDir="%OUT%\obj\\"` in its build environment. Set SRC and OUT as above. The project targets a static library. Inspect compiler and WDK diagnostics before starting PnP integration. The WDK target has not been built.

## Interface contract

[contract.h](contract.h) fixes the Windows little-endian v1 layout for x64. The proposed device type is 0x8001. One buffered IOCTL, function 0x800, requires both read and write access. The caller supplies exactly eight bytes containing version 1 and size 8, and a 64-byte output buffer. Reject unknown control codes and read/write IRPs. File create acquires an exclusive handle without radio activity. A RUN triggers one open, a 100 ms quiet interval and one close. Keep all addressing, security flags, time limits and payload operations outside the caller's control.

The reply contains version, size, generation, reason, a zero reserved field and two 20-byte completion records in open/close order. Each records lower I/O NTSTATUS, BRB NTSTATUS, Bluetooth status and peer refusal with independent availability indicators. A zero directional MTU means unavailable. A missing completion remains visibly absent. Use the actual returned values for the active generation. A Windows error before submission belongs to the I/O result and carries no valid BRB result. Complete malformed or unauthorized requests with a Windows error and zero output bytes. For a delivered diagnostic report, the IOCTL may succeed even when a lower operation failed. Cancellation of the upper IRP may itself yield no output. Record late lower completions in private, generation-labelled diagnostics.

[trial.c](trial.c) assumes a serialized dispatcher for every event on the same child. The first accepted RUN reserves the owner and generation. A second RUN gets busy even from the owner. Cleanup and explicit cancel must match that file and generation. Device-wide D0 exit and removal close admission even between runs. On a stop event, FINISH detaches the upper request once. If open is pending, issue one cancel; if a handle arrives afterwards, issue one close. A closing request owns its own storage and remains in flight after caller timeout. An unresolved close blocks new runs. Failed close quarantines the device until verified teardown. A successful open with a missing handle also quarantines it. No retry loop or data-transfer action exists.

The 5 s open deadline and 2 s close deadline bound caller waiting when timers are serviced. They cannot guarantee that a lower driver completes cancellation. The Windows client waits at most 8 s for the IOCTL and 2 s for cancellation, reports timeout even if completion wins late, and retains asynchronous storage until process exit. Kernel cleanup and actual Windows scheduling remain to be tested.

## KMDF integration review

C for this experiment maps directly to WDF, BRB and NTSTATUS types. The portable core can compile with the same C compiler as the WDK boundary. This choice applies only to EXP-007.

1. Use one amd64 function-driver Models entry with the literal ID `BTHENUM\{74ec2172-0bad-4d01-8f77-997b2be0722a}_VID&0001004c_PID&2030`. It matches a service and product, potentially across several physical units. Reject ambiguous present instances. Omit LOCALMFG, generic UUIDs, UARP, audio classes, class filters and radio matching. [A0 hardware IDs](../../docs/research/experiments/exp-007-a0-service-eligibility-2026-12-02.md)
2. On entering D0, acquire GUID_BTHDDI_PROFILE_DRIVER_INTERFACE and issue GET_ENUMINFO and GET_DEVINFO on that child's lower target. Use successful, size-checked results from the same lifetime. [wdk-transport.c](wdk-transport.c) checks the AAP UUID, vendor source, VID/PID and a valid paired peer address before preparing a freshly initialized open BRB. The enumerator Port can be undefined. A1 supplies PSM 0x1001. Authentication and encryption are mandatory. Request suppression of PIN prompts and stop on any prompt. [Enumerator metadata](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthddi/ns-bthddi-_bth_enumerator_info) · [Peer query](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ni-bthioctl-ioctl_internal_bthenum_get_devinfo)
3. Use a generation-owned lower WDFREQUEST and BRB for each operation. Preallocate close resources before open. Use the profile interface to initialize BRBs, format IOCTL_INTERNAL_BTH_SUBMIT_BRB with the BRB in Others.Argument1, and submit asynchronously with a completion routine. Report BthPort's inbound and outbound negotiated MTUs only when their result flags mark them valid. No ACL-transfer BRB, incoming server, PSM registration or application protocol is required. [BRB submission](https://learn.microsoft.com/en-us/windows-hardware/drivers/bluetooth/building-and-sending-a-brb) · [Open BRB](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthddi/ns-bthddi-_brb_l2ca_open_channel)
4. Proposed lab access is LocalSystem only, via a protected device DACL `D:P(A;;GA;;;SY)`, secure device opens, exclusive file creation and the dedicated interface GUID. Use an already authorized diagnostic context on the disposable target. The `authorized` argument in the replay models the access decision. Implement actual device security before publication of an interface. Test denial for standard users, elevated administrators outside that identity and a second file. Account for handle inheritance/duplication within the trusted context.
5. Wire EvtRequestCancel, file cleanup, remote disconnect and power/PnP events to the same serialized state changes. Pair WdfRequestMarkCancelableEx and WdfRequestUnmarkCancelable with explicit completion ownership. Serialize **actions as well as state changes** so a cancellation before lower submission cannot be lost. Do not hold the state lock across WDF sends, cancel routines or user completion. Retain the file, callback context, BRB and lower request independently of the upper request. A reference to the device object by itself cannot protect a freed generation context. Verify callback rundown, IRQL and surprise removal before releasing the profile interface. Resume requires fresh metadata and a new explicit RUN.

The Windows entry points, access control, timer dispatch, actual lower submission/cancellation and rundown are outstanding. They have no synthetic substitute for a kernel race test. The supplied WDK functions prepare BRBs and extract open evidence. They cannot install, load or submit a BRB. This boundary keeps offline work proportionate while both physical access and the stock socket's reachability remain unresolved.

## Provenance

Continuum authored the code and synthetic fixtures for this experiment under GPL-3.0-only with material Codex assistance. Windows SDK and WDK identifiers follow Microsoft's published interfaces. The inspected Microsoft samples use MS-PL at revision 39e0588ea6fed6b58ae127f3ffed33c9ef7d0b98. No sample implementation, vendor binary, proprietary payload or captured data was incorporated. Builds consume the user's own licensed toolchain. [Sample license](https://github.com/microsoft/Windows-driver-samples/blob/39e0588ea6fed6b58ae127f3ffed33c9ef7d0b98/LICENSE) · [Phase 1A provenance register](../../docs/research/phase-1a/sources.md)
