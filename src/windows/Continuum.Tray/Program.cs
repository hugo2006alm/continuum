// SPDX-License-Identifier: GPL-3.0-only
using System.Diagnostics;

namespace Continuum.Tray;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        ApplicationConfiguration.Initialize();
        using var context = new TrayContext();
        Application.Run(context);
    }
}

internal sealed class TrayContext : ApplicationContext
{
    private readonly TrayMenu menu;
    private readonly NotifyIcon icon;

    internal TrayContext()
    {
        menu = new TrayMenu(CoreAudioEndpoint.ReadDefaultName, OpenSoundSettings, ExitThread,
            message => MessageBox.Show(message, "Continuum", MessageBoxButtons.OK, MessageBoxIcon.Warning));
        icon = new NotifyIcon
        {
            Icon = SystemIcons.Information,
            Text = "Continuum - Windows default audio inputs and outputs",
            ContextMenuStrip = menu,
            Visible = true
        };
    }

    private static void OpenSoundSettings()
    {
        using var process = Process.Start(new ProcessStartInfo("ms-settings:sound") { UseShellExecute = true });
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            icon.Visible = false;
            icon.Dispose();
            menu.Dispose();
        }
        base.Dispose(disposing);
    }
}
