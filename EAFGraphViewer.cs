// Small Windows entry point: owns the private local viewer process and accepts RPH drops.
// Plotting and view editing open in the user's browser; no external server is used.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Collections.Generic;
using System.Net.WebSockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

public class GraphViewer : Form {
    private static readonly Color BrandRed = Color.FromArgb(200, 16, 46);
    private static readonly Color BrandDeepRed = Color.FromArgb(163, 13, 38);
    private static readonly Color Ink = Color.FromArgb(37, 41, 46);
    private static readonly Color Canvas = Color.FromArgb(238, 240, 242);
    private static readonly Color Border = Color.FromArgb(212, 216, 222);
    Label status = new Label();
    Button choose = new Button(), open = new Button();
    Button update = new Button();
    Process engine;
    string url;
    byte[] uploadKey;
    bool busy;

    static void StyleButton(Button button, bool primary = false) {
        if (SystemInformation.HighContrast) return;
        button.FlatStyle = FlatStyle.Flat;
        button.FlatAppearance.BorderColor = primary ? BrandRed : Border;
        button.FlatAppearance.MouseOverBackColor = primary ? BrandDeepRed : Canvas;
        button.BackColor = primary ? BrandRed : Color.White;
        button.ForeColor = primary ? Color.White : Ink;
        button.UseVisualStyleBackColor = false;
    }

    public GraphViewer(string[] args) {
        Text="Dauch | EAF Graph Viewer";Size=new Size(740,440);MinimumSize=new Size(620,400);
        StartPosition=FormStartPosition.CenterScreen;Font=new Font("Segoe UI",11);
        bool highContrast = SystemInformation.HighContrast;
        BackColor = highContrast ? SystemColors.Window : Canvas;
        ForeColor = highContrast ? SystemColors.WindowText : Ink;
        var banner = new Panel {Dock=DockStyle.Top,Height=90};
        var heading=new Label {Text="DAUCH  /  EAF GRAPH VIEWER",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleCenter,
            BackColor=highContrast ? SystemColors.Window : Ink,
            ForeColor=highContrast ? SystemColors.WindowText : Color.White,Font=new Font("Segoe UI",22,FontStyle.Bold)};
        banner.Controls.Add(heading);
        banner.Controls.Add(new Panel {Dock=DockStyle.Bottom,Height=5,BackColor=highContrast ? SystemColors.Highlight : BrandRed});
        Controls.Add(banner);
        var body=new FlowLayoutPanel {Dock=DockStyle.Fill,Padding=new Padding(25),FlowDirection=FlowDirection.TopDown,WrapContents=false,AutoScroll=true};
        Controls.Add(body);body.BringToFront();
        var drop=new Label {Text="Drop RPH recordings here",Height=80,Width=650,AllowDrop=true,
            BackColor=highContrast ? SystemColors.Window : Color.White,
            ForeColor=highContrast ? SystemColors.WindowText : BrandDeepRed,
            TextAlign=ContentAlignment.MiddleCenter,Font=new Font("Segoe UI",20,FontStyle.Bold)};
        body.Controls.Add(drop);
        body.Controls.Add(new Label {Text="Five starter views. Compare heats or cycle through them.",AutoSize=true,Margin=new Padding(0,12,0,12)});
        var buttons=new FlowLayoutPanel {Width=650,Height=50};
        choose.Text="Add RPH files";choose.Size=new Size(190,42);
        StyleButton(choose, true);
        StyleButton(open);
        open.Text="Open graph viewer";open.Size=new Size(200,42);open.Enabled=false;buttons.Controls.Add(choose);buttons.Controls.Add(open);body.Controls.Add(buttons);
        var installDir = AppDomain.CurrentDomain.BaseDirectory;
        var versionFile = Path.Combine(installDir, "VERSION.txt");
        var updateScript = Path.Combine(installDir, "Update-GraphViewer.ps1");
        string version = null;
        if (File.Exists(versionFile) && File.Exists(updateScript)) {
            // Version metadata is needed for updates, while the viewer can run without it.
            try { version = File.ReadAllText(versionFile).Trim(); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        if (version != null) {
            Text += " " + version;
            update.Text = "Check for updates";
            update.Size = new Size(205, 42);
            StyleButton(update);
            buttons.Controls.Add(update);
            body.Resize += (s,e) => {
                buttons.Width = Math.Max(400, body.ClientSize.Width - 60);
                buttons.Height = buttons.Width < 620 ? 96 : 50;
            };
            update.Click += (s,e) => CheckForUpdate(updateScript, installDir);
        }
        status.Size=new Size(650,75);status.Text="Starting viewer...";body.Controls.Add(status);
        body.Resize+=(s,e)=>{drop.Width=Math.Max(400,body.ClientSize.Width-60);status.Width=drop.Width;};
        choose.Click+=(s,e)=>{using(var d=new OpenFileDialog {Filter="RPH recordings (*.rph)|*.rph",Multiselect=true})if(d.ShowDialog()==DialogResult.OK)LoadFiles(d.FileNames);};
        open.Click+=(s,e)=>OpenViewer();
        DragEventHandler enter=(s,e)=>e.Effect=!busy&&url!=null&&e.Data.GetDataPresent(DataFormats.FileDrop)?DragDropEffects.Copy:DragDropEffects.None;
        DragEventHandler dropped=(s,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))LoadFiles((string[])e.Data.GetData(DataFormats.FileDrop));};
        AllowDrop=true;DragEnter+=enter;DragDrop+=dropped;drop.DragEnter+=enter;drop.DragDrop+=dropped;
        var engineMonitor = new System.Windows.Forms.Timer { Interval = 500 };
        engineMonitor.Tick += (s,e) => {
            if (busy || !engine.HasExited) return;
            engineMonitor.Stop();
            url = null;
            choose.Enabled = false;
            open.Enabled = false;
            status.Text = "The local viewer stopped. Close and reopen this window, then load your recordings again.\nYour saved views remain available.";
        };
        Shown+=async(s,e)=>{
            busy=true;choose.Enabled=false;
            try {
                var info=new ProcessStartInfo(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"engine","EAFGraphEngine.exe"),"--launcher"){
                    UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
                engine=Process.Start(info);
                var errors=engine.StandardError.ReadToEndAsync();
                var firstLine=engine.StandardOutput.ReadLineAsync();
                if(await Task.WhenAny(firstLine,Task.Delay(30000))!=firstLine)throw new Exception("The viewer took too long to start.");
                var credentials=(await firstLine ?? "").Split(' ');
                Uri parsed;
                if(credentials.Length!=2||!Uri.TryCreate(credentials[0],UriKind.Absolute,out parsed)||
                    parsed.Scheme!="http"||parsed.Host!="127.0.0.1"||parsed.UserInfo!=""||parsed.Query!=""||parsed.Fragment!="")
                    throw new Exception("The viewer did not start. "+(engine.HasExited?await errors:""));
                uploadKey=Convert.FromBase64String(credentials[1]);
                if(uploadKey.Length!=32)throw new Exception("The viewer did not provide a valid session key.");
                url=credentials[0];
                status.Text="Ready. Keep this window open while using the viewer.\nYour saved views remain available after closing.";open.Enabled=true;
                engineMonitor.Start();
            }catch(Exception ex){url=null;open.Enabled=false;try{if(engine!=null&&!engine.HasExited)engine.Kill();}catch(InvalidOperationException){}status.Text="Could not start the graph viewer.";MessageBox.Show(this,ex.Message,"Viewer startup");}
            finally{busy=false;choose.Enabled=url!=null;}
            if(url!=null){if(args.Length>0)LoadFiles(args);else OpenViewer();}
        };
        // Terminate only the service created by this window, never another viewer session.
        FormClosed+=(s,e)=>{engineMonitor.Dispose();try{if(engine!=null&&!engine.HasExited)engine.Kill();}catch(InvalidOperationException){}finally{if(engine!=null)engine.Dispose();}};
        FormClosing+=(s,e)=>{if(busy){e.Cancel=true;status.Text="Please wait for the current operation to finish.";}};
    }
    async void CheckForUpdate(string script, string installDir) {
        if (busy) return;
        busy = true;
        update.Enabled = false;
        choose.Enabled = false;
        var previousStatus = status.Text;
        bool restart = false;
        status.Text = "Checking GitHub for an update…";
        try {
            int engineId = engine == null || engine.HasExited ? 0 : engine.Id;
            string powershell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            string arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + script +
                "\" -InstallDir \"" + installDir.TrimEnd(Path.DirectorySeparatorChar) +
                "\" -LauncherId " + Process.GetCurrentProcess().Id + " -EngineId " + engineId;
            restart = await Task.Run(() => {
                using (var process = Process.Start(new ProcessStartInfo(powershell, arguments) {
                    UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Path.GetTempPath()
                })) {
                    process.WaitForExit();
                    if (process.ExitCode != 0 && process.ExitCode != 1 && process.ExitCode != 10)
                        throw new InvalidOperationException("The update helper could not run.");
                    return process.ExitCode == 10;
                }
            });
        } catch (Exception ex) {
            MessageBox.Show(this, ex.Message, "Viewer update");
        } finally {
            busy = false;
            update.Enabled = true;
            choose.Enabled = url != null;
            status.Text = previousStatus;
        }
        if (restart) Close();
    }
    async void OpenViewer(){try{await Task.Run(()=>Process.Start(new ProcessStartInfo(url){UseShellExecute=true}));}catch(Exception e){MessageBox.Show(this,e.Message,"Open viewer");}}
    static async Task<string> ReceiveUploadText(ClientWebSocket socket, int limit, CancellationToken cancel) {
        var buffer = new byte[8192];
        using (var response = new MemoryStream()) {
            WebSocketReceiveResult result;
            do {
                result = await socket.ReceiveAsync(new ArraySegment<byte>(buffer), cancel);
                if (result.MessageType != WebSocketMessageType.Text || response.Length + result.Count > limit)
                    throw new IOException("The viewer did not return a valid upload response.");
                response.Write(buffer, 0, result.Count);
            } while (!result.EndOfMessage);
            return Encoding.UTF8.GetString(response.ToArray());
        }
    }

    async Task UploadRecording(string file) {
        if (!file.EndsWith(".rph", StringComparison.OrdinalIgnoreCase))
            throw new IOException("Choose an RPH recording.");

        if (engine.HasExited) throw new IOException("The local viewer stopped. Restart it to load recordings.");
        var info = new FileInfo(file);
        if (!info.Exists) throw new IOException("The file could not be found.");
        if (info.Length > 128L * 1024 * 1024) throw new IOException("The file exceeds 128 MB.");

        var nonce = new byte[32];
        using (var random = RandomNumberGenerator.Create()) random.GetBytes(nonce);
        string challenge = "eaf-upload." + Hex(nonce);
        var endpoint = new UriBuilder(new Uri(url + "upload")) { Scheme = "ws" }.Uri;
        using (var socket = new ClientWebSocket())
        using (var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(2))) {
            socket.Options.Proxy = null;
            socket.Options.AddSubProtocol(challenge);
            var cancel = timeout.Token;
            await socket.ConnectAsync(endpoint, cancel);
            string proof = await ReceiveUploadText(socket, 64, cancel);
            using (var mac = new HMACSHA256(uploadKey)) {
                string expected = Hex(mac.ComputeHash(Encoding.ASCII.GetBytes(challenge)));
                if (proof.Length != expected.Length)
                    throw new IOException("The local viewer session could not be verified. Restart the viewer.");
                int mismatch = 0;
                for (int i = 0; i < expected.Length; i++) mismatch |= expected[i] ^ proof[i];
                if (mismatch != 0)
                    throw new IOException("The local viewer session could not be verified. Restart the viewer.");
            }
            var name = Encoding.UTF8.GetBytes(info.Name);
            using (var source = File.OpenRead(file)) {
                if (source.Length > 128L * 1024 * 1024) throw new IOException("The file exceeds 128 MB.");
                await socket.SendAsync(new ArraySegment<byte>(name), WebSocketMessageType.Text, true, cancel);
                var buffer = new byte[64 * 1024];
                long remaining = source.Length;
                do {
                    int count = source.Read(buffer, 0, (int)Math.Min(remaining, buffer.Length));
                    if (count == 0 && remaining > 0) throw new IOException("The recording file changed while loading.");
                    remaining -= count;
                    await socket.SendAsync(new ArraySegment<byte>(buffer, 0, count), WebSocketMessageType.Binary, remaining == 0, cancel);
                } while (remaining > 0);
            }
            string result = await ReceiveUploadText(socket, 2 * 1024 * 1024, cancel);
            if (result.StartsWith("{\"error\":", StringComparison.Ordinal)) throw new IOException(result);
        }
    }

    static string Hex(byte[] bytes) {
        return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
    }

    async void LoadFiles(string[] files) {
        if (busy || url == null || files.Length == 0) return;
        busy = true;
        choose.Enabled = false;
        status.Text = "Loading " + files.Length + " recording(s)...";
        try {
            var failures = await Task.Run(async () => {
                var errors = new List<string>();
                foreach (var file in files) {
                    try {
                        await UploadRecording(file);
                    } catch (Exception ex) {
                        int separator = Math.Max(file.LastIndexOf('\\'), file.LastIndexOf('/'));
                        errors.Add(file.Substring(separator + 1) + ": " + ex.Message);
                    }
                }
                return errors;
            });

            bool loaded = failures.Count < files.Length;
            if (failures.Count == 0) {
                status.Text = "Recordings loaded. Use Overlay files to compare, or Previous / Next to cycle.";
            } else {
                status.Text = loaded
                    ? "Some recordings could not load. Valid recordings are available in the viewer."
                    : "No recordings from this batch could load.";
                MessageBox.Show(this, string.Join(Environment.NewLine, failures), "Unable to load recording");
            }
            if (loaded) OpenViewer();
        } finally {
            busy = false;
            choose.Enabled = true;
        }
    }
    [STAThread]public static void Main(string[] args){Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new GraphViewer(args));}
}
