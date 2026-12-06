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

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr GetProp(IntPtr window, string name);

    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(IntPtr window, out uint processId);

    [DllImport("user32.dll")]
    static extern bool IsIconic(IntPtr window);

    [DllImport("user32.dll")]
    static extern bool IsWindowVisible(IntPtr window);

    [DllImport("user32.dll")]
    static extern bool ShowWindowAsync(IntPtr window, int command);

    [DllImport("user32.dll")]
    static extern bool SetForegroundWindow(IntPtr window);

    [DllImport("user32.dll")]
    static extern bool AllowSetForegroundWindow(uint processId);

    [STAThread]
    static void Main()
    {
        if (ActivateRunningWindow())
            return;
        SetCurrentProcessExplicitAppUserModelID("Uz.Codify.A01");
        var script = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "scripts", "desktop-launch.ps1");
        Application.EnableVisualStyles();
        using (var progress = new Form())
        {
            progress.Text = "A01 ochilmoqda";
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
                    MessageBox.Show(progress, "A01 ochilmadi. Internet va disk joyini tekshirib, ilovani qayta oching.\n\n" +
                        error.Message, "A01", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                finally { progress.Close(); }
            };
            Application.Run(progress);
            Environment.ExitCode = exitCode;
        }
    }

    static bool ActivateRunningWindow()
    {
        var home = Environment.GetEnvironmentVariable("HPA_HOME");
        if (String.IsNullOrWhiteSpace(home))
            home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "HermesPersonalAgent");
        try
        {
            var record = Path.Combine(home, "desktop-window");
            if (!File.Exists(record))
                return false;
            var fields = File.ReadAllText(record).Trim().Split(' ');
            uint expected;
            long handle;
            if (fields.Length != 2 || !UInt32.TryParse(fields[0], out expected) ||
                !Int64.TryParse(fields[1], out handle))
                return false;
            var window = new IntPtr(handle);
            uint owner;
            if (GetWindowThreadProcessId(window, out owner) == 0 || owner != expected ||
                GetProp(window, "Uz.Codify.A01.DesktopWindow") != new IntPtr(1))
                return false;
            if (IsIconic(window))
                ShowWindowAsync(window, 9); // SW_RESTORE
            else if (!IsWindowVisible(window))
                ShowWindowAsync(window, 5); // SW_SHOW
            if (!SetForegroundWindow(window))
            {
                AllowSetForegroundWindow(owner);
                var signal = Path.Combine(home, "desktop-focus");
                using (File.Open(signal, FileMode.OpenOrCreate, FileAccess.Write, FileShare.ReadWrite)) { }
                File.SetLastWriteTimeUtc(signal, DateTime.UtcNow);
            }
            return true;
        }
        catch (IOException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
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
