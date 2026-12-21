using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Windows.Forms;

[DataContract]
internal sealed class Release
{
    [DataMember(Name = "tag_name")] public string Tag;
    [DataMember(Name = "draft")] public bool Draft;
    [DataMember(Name = "prerelease")] public bool Preview;

    public static Version Parse(byte[] data)
    {
        using (var stream = new MemoryStream(data))
        {
            var release = (Release)new DataContractJsonSerializer(typeof(Release)).ReadObject(stream);
            if (release == null || release.Draft || release.Preview ||
                !Regex.IsMatch(release.Tag ?? "", @"\Av[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}\z"))
                throw new InvalidDataException("Invalid stable release.");
            return Version.Parse(release.Tag.Substring(1));
        }
    }

    public static bool Verify(string manifest, string file, byte[] bytes)
    {
        var entries = manifest.Split('\n').Select(line => Regex.Split(line.Trim(), @"\s+"))
            .Where(fields => fields.Length == 2 && fields[1].TrimStart('*') == file).ToArray();
        using (var hash = SHA256.Create())
        {
            var actual = BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "");
            return entries.Length == 1 && actual.Equals(entries[0][0], StringComparison.OrdinalIgnoreCase);
        }
    }
}

internal sealed class Tray : ApplicationContext
{
    const string Repo = "Mori-Takahashi/htb-tray";
    static readonly Version Current = new Version(Assembly.GetExecutingAssembly().GetName().Version.ToString(3));
    readonly NotifyIcon icon = new NotifyIcon();
    readonly Timer timer = new Timer { Interval = 5000 };
    readonly ToolStripMenuItem address = new ToolStripMenuItem();
    readonly ToolStripMenuItem update = new ToolStripMenuItem("Check for updates...");
    readonly HttpClient http = new HttpClient { Timeout = TimeSpan.FromSeconds(60),
                                                MaxResponseContentBufferSize = 32 * 1024 * 1024 };
    string ip;

    Tray()
    {
        http.DefaultRequestHeaders.UserAgent.ParseAdd("htb-tray/" + Current);
        var menu = new ContextMenuStrip();
        menu.Items.Add("htb-tray " + Current).Enabled = false;
        menu.Items.Add(address);
        address.Click += delegate { Try(() => Clipboard.SetText(ip)); };
        menu.Items.Add("Open OpenVPN GUI", null, OpenVpn);
        menu.Items.Add("Edit hosts (UAC)...", null, delegate {
            var system = Environment.SystemDirectory;
            Try(() => Process.Start(new ProcessStartInfo(Path.Combine(system, "notepad.exe"),
                "\"" + Path.Combine(system, @"drivers\etc\hosts") + "\"") {
                    Verb = "runas", UseShellExecute = true
                }));
        });
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add(update);
        update.Click += CheckUpdate;
        menu.Items.Add("Exit", null, delegate { ExitThread(); });
        icon.ContextMenuStrip = menu;
        icon.DoubleClick += OpenVpn;
        timer.Tick += RefreshStatus;
        RefreshStatus(null, EventArgs.Empty);
        icon.Visible = true;
        timer.Start();
    }

    static void Try(Action action)
    {
        try { action(); }
        catch (Exception ex) { MessageBox.Show(ex.Message, "htb-tray"); }
    }

    void OpenVpn(object sender, EventArgs args)
    {
        string gui = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                                  @"OpenVPN\bin\openvpn-gui.exe");
        if (File.Exists(gui)) Try(() => Process.Start(gui));
        else MessageBox.Show("Install OpenVPN GUI in the default location first.", "htb-tray");
    }

    void RefreshStatus(object sender, EventArgs args)
    {
        ip = null;
        try
        {
            ip = NetworkInterface.GetAllNetworkInterfaces()
                .Where(n => n.OperationalStatus == OperationalStatus.Up &&
                    Regex.IsMatch(n.Description + " " + n.Name, "OpenVPN|TAP-Windows|Wintun", RegexOptions.IgnoreCase))
                .SelectMany(n => n.GetIPProperties().UnicastAddresses)
                .Where(a => a.Address.AddressFamily == AddressFamily.InterNetwork)
                .Select(a => a.Address.ToString()).FirstOrDefault();
        }
        catch (NetworkInformationException) { }
        icon.Icon = ip == null ? SystemIcons.Application : SystemIcons.Information;
        icon.Text = "htb-tray | " + (ip ?? "No VPN adapter detected");
        address.Enabled = ip != null;
        address.Text = ip == null ? "No VPN IPv4" : "Copy VPN IP: " + ip;
    }

    async void CheckUpdate(object sender, EventArgs args)
    {
        update.Enabled = false;
        try
        {
            var next = Release.Parse(await http.GetByteArrayAsync(
                "https://api.github.com/repos/" + Repo + "/releases/latest"));
            if (next <= Current)
            {
                MessageBox.Show("Up to date: " + Current, "htb-tray");
                return;
            }
            if (MessageBox.Show("Download and run the installer for " + next + "?", "htb-tray",
                MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
            string url = "https://github.com/" + Repo + "/releases/download/v" + next + "/";
            string file = "htb-tray_" + next + "_windows_x64.exe";
            var sums = await http.GetStringAsync(url + "SHA256SUMS");
            var bytes = await http.GetByteArrayAsync(url + file);
            if (!Release.Verify(sums, file, bytes)) throw new InvalidDataException("Checksum mismatch.");
            var folder = Directory.CreateDirectory(Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N")));
            var path = Path.Combine(folder.FullName, file);
            File.WriteAllBytes(path, bytes);
            Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
            ExitThread();
        }
        catch (Exception ex) { MessageBox.Show("Update failed: " + ex.Message, "htb-tray"); }
        finally { if (!update.IsDisposed) update.Enabled = true; }
    }

    protected override void ExitThreadCore()
    {
        timer.Dispose();
        http.Dispose();
        icon.Visible = false;
        icon.ContextMenuStrip.Dispose();
        icon.Dispose();
        base.ExitThreadCore();
    }

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--selftest")
        {
            byte[] sample = System.Text.Encoding.UTF8.GetBytes("{\"tag_name\":\"v1.2.3\"}");
            const string line = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  setup.exe";
            return Release.Parse(sample) == new Version(1, 2, 3)
                && Release.Verify(line, "setup.exe", new byte[0])
                && !Release.Verify(line, "setup.exe", sample)
                && !Release.Verify(line + "\n" + line, "setup.exe", new byte[0]) ? 0 : 1;
        }
        using (var mutex = new System.Threading.Mutex(false, @"Local\MoriTakahashi.htb-tray"))
        {
            if (!mutex.WaitOne(0)) return 0;
            Application.EnableVisualStyles();
            Application.Run(new Tray());
        }
        return 0;
    }
}
