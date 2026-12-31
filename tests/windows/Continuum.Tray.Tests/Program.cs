// SPDX-License-Identifier: GPL-3.0-only
using Continuum.Tray;
using System.Runtime.InteropServices;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length != 0 && args is not ["--synthetic-only"])
        {
            Console.Error.WriteLine("Usage: Continuum.Tray.Tests [--synthetic-only]");
            return 2;
        }
        Application.EnableVisualStyles();
        string? endpoint = "Speakers (Test)";
        int settingsClicks = 0;
        int exits = 0;
        var errors = new List<string>();
        string? calls = "Calls & Chat";
        string? mediaInput = "Line in";
        string? callInput = "Headset &Mic";
        using var menu = new TrayMenu((flow, role) => (flow, role) switch
        {
            (EndpointFlow.Render, EndpointRole.Multimedia) => endpoint,
            (EndpointFlow.Render, EndpointRole.Communications) => calls,
            (EndpointFlow.Capture, EndpointRole.Multimedia) => mediaInput,
            (EndpointFlow.Capture, EndpointRole.Communications) => callInput,
            _ => throw new ArgumentOutOfRangeException(nameof(role))
        }, () => settingsClicks++, () => exits++, errors.Add);
        menu.RefreshStatus();
        Equal("Speakers (Test)", menu.Items["status"]!.Text, "Known endpoint");
        var communicationStatus = menu.Items["communications"]!;
        Equal("Calls && Chat", communicationStatus.Text, "Distinct communications default");
        Equal("Calls & Chat", communicationStatus.AccessibleName, "Literal communications label");
        var mediaCapture = menu.Items["mediaInput"]!;
        var callCapture = menu.Items["callInput"]!;
        Equal("Line in", mediaCapture.Text, "Distinct multimedia input");
        Equal("Headset &&Mic", callCapture.Text, "Escape communications input");
        Equal("Headset &Mic", callCapture.AccessibleName, "Literal accessible input");
        callInput = null;
        menu.RefreshStatus();
        Equal("Unknown / unavailable", callCapture.Text, "No stale or substituted communications input");
        Equal("Unknown / unavailable", callCapture.AccessibleName, "No stale accessible input");
        Equal("Line in", mediaCapture.Text, "Missing call input leaves multimedia input intact");
        Equal("Calls && Chat", communicationStatus.Text, "Missing input leaves output intact");
        mediaInput = " ";
        callInput = "USB\u202eMic";
        calls = null;
        menu.RefreshStatus();
        Equal("Unknown / unavailable", communicationStatus.Text, "No stale communications default");
        Equal("Speakers (Test)", menu.Items["status"]!.Text, "No fallback between roles");
        Equal("Unknown / unavailable", mediaCapture.Text, "Blank multimedia input");
        Equal("USB Mic", callCapture.Text, "Input recovers independently of output");
        calls = endpoint;
        menu.RefreshStatus();
        Equal(menu.Items["status"]!.Text, communicationStatus.Text, "Equal names retained separately");
        endpoint = null;
        menu.RefreshStatus();
        Equal("Unknown / unavailable", menu.Items["status"]!.Text, "No stale endpoint");
        Equal("Speakers (Test)", communicationStatus.Text, "Communications survives missing multimedia");
        endpoint = "\r\n\t";
        menu.RefreshStatus();
        Equal("Unknown / unavailable", menu.Items["status"]!.Text, "Blank endpoint");
        endpoint = "Headset &Speakers";
        menu.RefreshStatus();
        Equal("Headset &&Speakers", menu.Items["status"]!.Text, "Literal ampersand display");
        Equal(false, Control.IsMnemonic('S', menu.Items["status"]!.Text), "No competing device-name mnemonic");
        Equal(true, string.IsNullOrEmpty(menu.Items["status"]!.AccessibilityObject.KeyboardShortcut), "No status accessibility shortcut");
        Equal("Headset &Speakers", menu.Items["status"]!.AccessibleName, "Literal accessible ampersand");
        endpoint = "A\u2028B\u2029C\u202eD\u2066E\u2069F 👩‍💻";
        menu.RefreshStatus();
        Equal("A B C D E F 👩‍💻", menu.Items["status"]!.Text, "Normalize line, paragraph and bidi controls; preserve emoji joiner");
        Equal("A B C D E F 👩‍💻", menu.Items["status"]!.AccessibleName, "Safe literal accessible endpoint");
        endpoint = "A\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u206a\u206b\u206c\u206d\u206e\u206fB";
        menu.RefreshStatus();
        Equal("A" + new string(' ', 18) + "B", menu.Items["status"]!.Text, "All targeted bidi controls removed from display");
        endpoint = "A\u200cB 👩‍💻";
        menu.RefreshStatus();
        Equal("A\u200cB 👩‍💻", menu.Items["status"]!.Text, "Preserve Unicode joining characters");
        endpoint = new string('&', 73);
        menu.RefreshStatus();
        Equal(new string('&', 144) + "…", menu.Items["status"]!.Text, "Escape after bounding");
        Equal(new string('&', 72) + "…", menu.Items["status"]!.AccessibleName, "Accessible bound uses literal text");
        endpoint = "  A\r\nB  ";
        menu.RefreshStatus();
        Equal("A  B", menu.Items["status"]!.Text, "Single-line endpoint name");
        endpoint = string.Concat(Enumerable.Repeat("🎧", 73));
        menu.RefreshStatus();
        Equal(string.Concat(Enumerable.Repeat("🎧", 72)) + "…", menu.Items["status"]!.Text, "Grapheme-safe bound");
        Equal(menu.Items["status"]!.Text, menu.Items["status"]!.AccessibleName, "Accessible status");
        // A disconnected COM object or failed role read must not leave the previous
        // device name on screen or prevent the remaining roles from refreshing.
        var roles = new[] {
            (EndpointFlow.Render, EndpointRole.Multimedia, "status"),
            (EndpointFlow.Render, EndpointRole.Communications, "communications"),
            (EndpointFlow.Capture, EndpointRole.Multimedia, "mediaInput"),
            (EndpointFlow.Capture, EndpointRole.Communications, "callInput")
        };
        foreach (var fault in new Exception[] {
            new COMException("private synthetic detail"),
            new InvalidComObjectException("private synthetic detail"),
            new InvalidCastException("private synthetic detail")
        })
        {
            foreach (var failingRole in roles)
            {
                bool fail = false;
                string prefix = "Previous";
                var reads = new List<(EndpointFlow, EndpointRole)>();
                using var faultMenu = new TrayMenu((flow, role) =>
                {
                    reads.Add((flow, role));
                    if (fail && (flow, role) == (failingRole.Item1, failingRole.Item2))
                        throw fault;
                    return prefix + " " + flow + " " + role;
                }, () => settingsClicks++, () => exits++, errors.Add);
                faultMenu.RefreshStatus();
                foreach (var (flow, role, key) in roles)
                    Equal("Previous " + flow + " " + role, faultMenu.Items[key]!.AccessibleName, "Initial status");
                fail = true;
                prefix = "Current";
                reads.Clear();
                faultMenu.RefreshStatus();
                Equal(4, reads.Count, "All roles attempted despite read failure");
                Equal(4, reads.Distinct().Count(), "Each role attempted exactly once");
                foreach (var (flow, role, key) in roles)
                {
                    string expected = key == failingRole.Item3 ? "Unknown / unavailable" : "Current " + flow + " " + role;
                    Equal(expected, faultMenu.Items[key]!.Text, "Failed refresh must not retain stale text");
                    Equal(expected, faultMenu.Items[key]!.AccessibleName, "Failed refresh must not retain stale accessibility");
                }
                fail = false;
                prefix = "Recovered";
                faultMenu.RefreshStatus();
                foreach (var (flow, role, key) in roles)
                    Equal("Recovered " + flow + " " + role, faultMenu.Items[key]!.AccessibleName, "Recovery after previous fault");
            }
        }
        Equal(0, errors.Count, "Endpoint read failures do not show private error details");
        Equal(0, settingsClicks, "Reading status never opens settings");
        ((ToolStripMenuItem)menu.Items["soundSettings"]!).PerformClick();
        Equal(1, settingsClicks, "Explicit settings action");
        Equal(0, errors.Count, "Successful settings action");
        ((ToolStripMenuItem)menu.Items["exit"]!).PerformClick();
        Equal(1, exits, "Explicit exit action");
        using var failingMenu = new TrayMenu((_, _) => null,
            () => throw new System.ComponentModel.Win32Exception("test-only private details"),
            () => { }, errors.Add);
        ((ToolStripMenuItem)failingMenu.Items["soundSettings"]!).PerformClick();
        Equal(1, errors.Count, "Settings failure uses safe error UI");
        Equal("Could not open Windows Sound settings. Open Settings > System > Sound manually.", errors[0], "No private exception text");

        if (args is ["--synthetic-only"])
        {
            Console.WriteLine("PASS: synthetic input and output roles, 12 independent interop failure and recovery cases, label safety, accessibility and menu actions");
            return 0;
        }

        // The real adapter is read-only. Report only known/unknown; do not log the device name.
        using var nativeMenu = new TrayMenu(CoreAudioEndpoint.ReadDefaultName, () => { }, () => { }, _ => { });
        nativeMenu.RefreshStatus();
        if (string.IsNullOrWhiteSpace(nativeMenu.Items["communications"]!.Text))
            throw new InvalidOperationException("FAIL: empty communications status");
        foreach (var key in new[] { "mediaInput", "callInput" })
            if (string.IsNullOrWhiteSpace(nativeMenu.Items[key]!.Text))
                throw new InvalidOperationException("FAIL: empty input status");
        string? nativeStatus = nativeMenu.Items["status"]!.Text;
        if (string.IsNullOrWhiteSpace(nativeStatus)) throw new InvalidOperationException("FAIL: empty native status");
        Console.WriteLine(nativeStatus == "Unknown / unavailable" ? "Native default: unknown" : "Native default: known");
        Console.WriteLine("PASS: actual menu model known/unknown, name bounds, accessibility, explicit actions, safe settings failure and native read-only adapter");
        return 0;
    }

    private static void Equal<T>(T expected, T actual, string label)
    {
        if (!EqualityComparer<T>.Default.Equals(expected, actual))
            throw new InvalidOperationException($"FAIL: {label}: expected {expected}; received {actual}");
    }
}
