# Experimental Windows tray shell

Partial work for [#33](https://github.com/hugo2006alm/continuum/issues/33). This is a read-only prototype, not an accepted UI framework or transport ADR, a release, or AirPods support.

## What the shell does

- Shows separate Windows default multimedia and communications input and output names ([Core Audio roles](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/ne-mmdeviceapi-erole)) or `Unknown / unavailable` for each missing endpoint in the notification-area menu. Equal names do not prove device identity; no default indicates microphone use or an active call. The four defaults are read sequentially, not atomically. If a role is unavailable or its read fails with a COM, invalid COM object or interface-cast exception, that role becomes `Unknown / unavailable` for the current refresh; the other roles are still queried. The snapshot is refreshed when the menu opens, not continuously, and does not establish actual playback, per-app routing, AirPods ownership, connection, or audio quality.
- `Open Windows Sound settings` opens the ordinary Settings page on explicit request; the user selects any route there. No endpoint, pairing, driver, access, account, startup, network, or audio changes are performed by Continuum.
- `Exit Continuum` removes the tray icon and exits. No instrumentation, recording, identifier logging, settings persistence, or background polling.

## Local build and verification

Use Windows 11 with the supported [.NET 10 SDK](https://dotnet.microsoft.com/en-us/download/dotnet/10.0) and Desktop Runtime. The shell uses Windows Forms and the platform Core Audio API; there are no NuGet package dependencies. From the repository root in PowerShell, use an output directory **outside** the checkout:

```powershell
$artifacts = Join-Path $env:TEMP 'continuum-tray-build'
dotnet build src/windows/Continuum.Tray/Continuum.Tray.csproj -c Release --artifacts-path $artifacts
dotnet build tests/windows/Continuum.Tray.Tests/Continuum.Tray.Tests.csproj -c Release --artifacts-path $artifacts
dotnet (Join-Path $artifacts 'bin/Continuum.Tray.Tests/release/Continuum.Tray.Tests.dll')
```

The executable is `bin/Continuum.Tray/release/Continuum.Tray.exe` under `$artifacts`. Run it in the interactive desktop only when wanted. Right-click its notification-area icon (including the hidden-icons area); compare both roles to the Playback and Recording defaults in Settings > System > Sound > More sound settings, choose the explicit Settings item, then exit. On a host without a default endpoint, the menu must say `Unknown / unavailable`; it must never claim an audible route or switch anything itself. A keyboard/accessibility and visual tray/sound-page run is required before claiming the interactive workflow is verified.

Append `--synthetic-only` to the test DLL command to skip native endpoint reads. With no arguments, the non-foreground test harness exercises the same menu objects and click handlers with synthetic endpoint states, independent role read and recovery failures, safe settings-launch failure, and the real read-only Windows endpoint adapter. It does not open Settings, show the tray icon, play sound, record audio, or validate AirPods. Tests report only whether the native endpoint name was known, not its contents.

## Platform and provenance

- Independently authored C#; materially assisted by Codex. Project source is GPL-3.0-only. No external source copied or third-party assets vendored. The tray uses the operating system's standard information icon.
- This source-only, framework-dependent prototype targets .NET 10 LTS (build verification: SDK 10.0.405, Windows Desktop Runtime 10.0.16; [official release metadata](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json)). Windows Forms source is [MIT](https://github.com/dotnet/winforms/blob/main/LICENSE.TXT); [.NET Windows binary licensing](https://github.com/dotnet/core/blob/main/license-information-windows.md) and [asset licensing/notice obligations](https://github.com/dotnet/core/blob/main/license-information.md) apply to any future redistribution, including the generated app host. No runtime, SDK or executable is redistributed by this source change; review all necessary notices before packaging. The proof-of-concept does not select a final UI framework.
- Platform contracts: [default endpoint and role](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nf-mmdeviceapi-immdeviceenumerator-getdefaultaudioendpoint), [render and capture flows](https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/ne-mmdeviceapi-edataflow), [endpoint friendly-name property](https://learn.microsoft.com/en-us/windows/win32/coreaudio/device-properties), [notification area menu](https://learn.microsoft.com/en-us/dotnet/desktop/winforms/controls/how-to-associate-a-shortcut-menu-with-a-windows-forms-notifyicon-component), and [Settings URI](https://learn.microsoft.com/en-us/windows/apps/develop/launch/launch-settings-app).

The #33 acceptance remains open: there is no automatic/manual preference control, actual route switching, hardware transport, installer, or full native parity. Existing #20/#21 and Gate B/C remain unchanged. Do not use this proof-of-concept to bypass the architecture or release gates.
