// SPDX-License-Identifier: GPL-3.0-only
using System.ComponentModel;
using System.Globalization;
using System.Runtime.InteropServices;

namespace Continuum.Tray;

internal sealed class TrayMenu : ContextMenuStrip
{
    private readonly Func<EndpointFlow, EndpointRole, string?> readDefaultName;
    private readonly ToolStripLabel status = new() { Name = "status", Text = "Unknown / unavailable" };

    private readonly ToolStripLabel communications = new() { Name = "communications", Text = "Unknown / unavailable" };

    private readonly ToolStripLabel mediaInput = new() { Name = "mediaInput", Text = "Unknown / unavailable" };
    private readonly ToolStripLabel callInput = new() { Name = "callInput", Text = "Unknown / unavailable" };

    internal TrayMenu(Func<EndpointFlow, EndpointRole, string?> readDefaultName, Action openSoundSettings, Action exit, Action<string> showError)
    {
        this.readDefaultName = readDefaultName;
        Items.Add(new ToolStripLabel("Windows default multimedia output"));
        Items.Add(status);
        Items.Add(new ToolStripLabel("Windows default communications output"));
        Items.Add(communications);
        Items.Add(new ToolStripSeparator());
        Items.Add(new ToolStripLabel("Windows default multimedia input"));
        Items.Add(mediaInput);
        Items.Add(new ToolStripLabel("Windows default communications input"));
        Items.Add(callInput);
        Items.Add(new ToolStripSeparator());
        var settings = new ToolStripMenuItem("Open Windows &Sound settings") { Name = "soundSettings" };
        settings.Click += (_, _) =>
        {
            try
            {
                openSoundSettings();
            }
            catch (Exception exception) when (exception is Win32Exception or InvalidOperationException)
            {
                showError("Could not open Windows Sound settings. Open Settings > System > Sound manually.");
            }
        };
        Items.Add(settings);
        var quit = new ToolStripMenuItem("E&xit Continuum") { Name = "exit" };
        quit.Click += (_, _) => exit();
        Items.Add(quit);
        Opening += (_, _) => RefreshStatus();
    }

    // Query only when the user opens the menu. Never keep a stale default after failure.
    internal void RefreshStatus()
    {
        RefreshRole(status, EndpointFlow.Render, EndpointRole.Multimedia);
        RefreshRole(communications, EndpointFlow.Render, EndpointRole.Communications);
        RefreshRole(mediaInput, EndpointFlow.Capture, EndpointRole.Multimedia);
        RefreshRole(callInput, EndpointFlow.Capture, EndpointRole.Communications);
    }

    private void RefreshRole(ToolStripLabel status, EndpointFlow flow, EndpointRole role)
    {
        string? value;
        try
        {
            value = readDefaultName(flow, role);
        }
        catch (Exception exception) when (exception is COMException or InvalidComObjectException or InvalidCastException)
        {
            // An interop failure (including COM cleanup after a native read) must
            // not retain a previous name, expose exception details or skip other roles.
            value = null;
        }
        SetStatus(status, value);
    }

    private static void SetStatus(ToolStripLabel status, string? value)
    {
        var name = value is null ? "" : string.Concat(value.Select(c => IsUnsafeLabelCharacter(c) ? ' ' : c)).Trim();
        var literal = "Unknown / unavailable";
        if (name.Length != 0)
        {
            var text = new StringInfo(name);
            literal = text.LengthInTextElements > 72 ? text.SubstringByTextElements(0, 72) + "…" : name;
        }
        // ToolStrip interprets ampersands as mnemonics; accessibility needs the literal name.
        status.Text = literal.Replace("&", "&&", StringComparison.Ordinal);
        status.AccessibleName = literal;
    }
    // Keep ZWJ/ZWNJ and ordinary Unicode text; only remove display-changing controls.
    private static bool IsUnsafeLabelCharacter(char value) =>
        char.IsControl(value) || value is '\u2028' or '\u2029' or '\u061c' or '\u200e' or '\u200f'
        or >= '\u202a' and <= '\u202e' or >= '\u2066' and <= '\u206f';
}
