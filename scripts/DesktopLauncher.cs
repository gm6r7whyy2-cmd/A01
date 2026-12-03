using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;

class DesktopLauncher
{
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    static extern int SetCurrentProcessExplicitAppUserModelID(string id);

    [STAThread]
    static void Main()
    {
        SetCurrentProcessExplicitAppUserModelID("Uz.AgentOS.Yordamchi");
        var script = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "scripts", "desktop-launch.ps1");
        Application.EnableVisualStyles();
        using (var progress = new Form())
        {
            progress.Text = "AgentOS ochilmoqda";
            progress.Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            progress.StartPosition = FormStartPosition.CenterScreen;
            progress.FormBorderStyle = FormBorderStyle.FixedDialog;
            progress.ControlBox = false;
            progress.Width = 450;
            progress.Height = 155;
            var copy = new Label { Dock = DockStyle.Top, Height = 54, Padding = new System.Windows.Forms.Padding(16),
                Text = "Birinchi ochilishda kerakli qismlar yuklanadi. Internetga ulangan holda kuting." };
            progress.Controls.Add(new ProgressBar { Dock = DockStyle.Bottom, Height = 16, Style = ProgressBarStyle.Marquee });
            progress.Controls.Add(copy);
            var exitCode = 0;
            progress.Shown += async (sender, args) =>
            {
                try
                {
                    await Task.Run(() => Launch(script));
                }
                catch (Exception error)
                {
                    exitCode = 1;
                    MessageBox.Show(progress, "AgentOS ochilmadi. Internet va disk joyini tekshirib, ilovani qayta oching.\n\n" +
                        error.Message, "AgentOS", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                finally { progress.Close(); }
            };
            Application.Run(progress);
            Environment.ExitCode = exitCode;
        }
    }

    static void Launch(string script)
    {
        var start = new ProcessStartInfo("powershell.exe",
            "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\"");
        start.UseShellExecute = false;
        start.CreateNoWindow = true;
        using (var setup = Process.Start(start))
        {
            setup.WaitForExit();
            if (setup.ExitCode != 0)
                throw new Exception("Texnik jurnal: " + Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Yordamchi-Desktop", "setup.log"));
        }
    }
}
