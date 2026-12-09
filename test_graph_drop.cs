// Exercises the packaged WinForms launcher using injected drag events and its owned engine.
using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;

class DropCheck {
    delegate bool WindowCallback(IntPtr window, IntPtr parameter);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] static extern bool EnumThreadWindows(uint thread, WindowCallback callback, IntPtr parameter);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr window, WindowCallback callback, IntPtr parameter);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr window, StringBuilder text, int length);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr window, uint message, IntPtr wParam, IntPtr lParam);

    static string WindowText(IntPtr window) {
        var text = new StringBuilder(4096);
        GetWindowText(window, text, text.Capacity);
        return text.ToString();
    }

    static void Drop(Form form, BindingFlags flags, params string[] paths) {
        var data = new DataObject(DataFormats.FileDrop, paths);
        var args = new DragEventArgs(data, 0, 0, 0, DragDropEffects.Copy, DragDropEffects.None);
        typeof(Control).GetMethod("OnDragEnter", flags).Invoke(form, new object[]{args});
        if (args.Effect != DragDropEffects.Copy) throw new Exception("Drop rejected");
        typeof(Control).GetMethod("OnDragDrop", flags).Invoke(form, new object[]{args});
    }

    static void CheckFiles(string url, string[] expected) {
        using (var client = new WebClient {Proxy = null}) {
            string state = client.DownloadString(url + "state");
            var data = new JavaScriptSerializer().DeserializeObject(state);
            var root = (System.Collections.Generic.Dictionary<string, object>)data;
            var records = (object[])root["files"];
            var names = records.Cast<System.Collections.Generic.Dictionary<string, object>>()
                .Select(record => (string)record["name"]).ToArray();
            int count = records.Length;
            var missing = expected.Select(Path.GetFileName).Except(names);
            if (count != expected.Length || missing.Any())
                throw new Exception("Expected " + expected.Length + " recordings, loaded " + count +
                    ". Missing: " + string.Join(", ", missing));
        }
    }

    [STAThread] static int Main(string[] args) {
        bool engineExit = args.Length == 3 && args[2] == "--engine-exit";
        bool lockedVersion = args.Length > 2 && args[2] == "--locked-version";
        bool startup = args.Length > 2 && args[2] == "--startup-mixed";
        bool mixed = startup || (args.Length > 2 && args[2] == "--mixed");
        var paths = args.Skip(mixed || lockedVersion ? 3 : 2).ToArray();
        if ((mixed && paths.Length != 4) || (!engineExit && paths.Length == 0)) {
            Console.WriteLine("Usage: DropCheck launcher settings [--mixed | --startup-mixed] paths");
            Console.WriteLine("For --mixed pass valid, corrupt, valid, and a separate valid retry file.");
            Console.WriteLine("Usage: DropCheck launcher settings --engine-exit");
            Console.WriteLine("Usage: DropCheck launcher settings --locked-version paths");
            return 2;
        }

        Environment.SetEnvironmentVariable("LOCALAPPDATA", Path.GetFullPath(args[1]));
        string launcher = Path.GetFullPath(args[0]);
        var type = Assembly.LoadFrom(launcher).GetType("GraphViewer");
        Form form;
        try {
            using (var versionLock = lockedVersion
                ? File.Open(Path.Combine(Path.GetDirectoryName(launcher), "VERSION.txt"), FileMode.Open, FileAccess.Read, FileShare.None)
                : null) {
                form = (Form)Activator.CreateInstance(type, new object[]{startup ? paths.Take(3).ToArray() : new string[0]});
            }
        } catch (TargetInvocationException ex) {
            Console.WriteLine("FAIL: launcher could not start: " + ex.InnerException.Message);
            return 1;
        }
        var flags = BindingFlags.NonPublic | BindingFlags.Instance;
        if (lockedVersion && ((Button)type.GetField("update", flags).GetValue(form)).Parent != null) {
            Console.WriteLine("FAIL: launcher offered updates without a readable version");
            form.Dispose();
            return 1;
        }
        var picker = (Button)type.GetField("choose", flags).GetValue(form);
        var timer = new Timer {Interval = 250};
        bool passed = false;
        int ticks = 0, phase = startup ? 1 : 0;
        int engineStoppedAt = 0;
        System.Diagnostics.Process stoppedEngine = null;
        string warning = "";
        timer.Tick += (s, e) => {
            try {
                if (++ticks > 160) {
                    Console.WriteLine("FAIL: launcher/drop timed out");
                    var engine = (System.Diagnostics.Process)type.GetField("engine", flags).GetValue(form);
                    if (engine != null && !engine.HasExited) engine.Kill();
                    Environment.Exit(1);
                }

                if (mixed) {
                    EnumThreadWindows(GetCurrentThreadId(), (window, parameter) => {
                        if (WindowText(window) != "Unable to load recording") return true;
                        EnumChildWindows(window, (child, ignored) => {
                            warning += WindowText(child) + "\n";
                            return true;
                        }, IntPtr.Zero);
                        PostMessage(window, 0x0010, IntPtr.Zero, IntPtr.Zero); // WM_CLOSE
                        return false;
                    }, IntPtr.Zero);
                }

                var url = (string)type.GetField("url", flags).GetValue(form);
                var busy = (bool)type.GetField("busy", flags).GetValue(form);
                if (engineExit) {
                    var open = (Button)type.GetField("open", flags).GetValue(form);
                    if (stoppedEngine == null) {
                        if (url == null || busy) return;
                        if (!picker.Enabled || !open.Enabled) throw new Exception("Ready launcher controls are disabled");
                        CheckFiles(url, new string[0]);
                        stoppedEngine = (System.Diagnostics.Process)type.GetField("engine", flags).GetValue(form);
                        stoppedEngine.Kill();
                        return;
                    }
                    if (!stoppedEngine.HasExited) return;
                    if (engineStoppedAt == 0) engineStoppedAt = ticks;
                    if (ticks - engineStoppedAt < 12) return;
                    if (open.Enabled || picker.Enabled)
                        throw new Exception("The stopped engine left Open graph viewer or Add RPH files enabled");
                    var drag = new DragEventArgs(new DataObject(DataFormats.FileDrop, new[]{"example.rph"}), 0, 0, 0, DragDropEffects.Copy, DragDropEffects.None);
                    typeof(Control).GetMethod("OnDragEnter", flags).Invoke(form, new object[]{drag});
                    if (drag.Effect != DragDropEffects.None) throw new Exception("The stopped engine still accepts drops");
                    var status = (Label)type.GetField("status", flags).GetValue(form);
                    if (status.Text.IndexOf("reopen", StringComparison.OrdinalIgnoreCase) < 0)
                        throw new Exception("The launcher does not tell the operator how to recover");
                    passed = true;
                    timer.Stop();
                    form.Close();
                    return;
                }
                if (url == null || busy) return;
                if (!picker.Enabled) throw new Exception("File picker stayed disabled");
                if (phase == 0) {
                    phase = 1;
                    Drop(form, flags, mixed ? paths.Take(3).ToArray() : paths);
                    return;
                }
                if (mixed && phase == 1) {
                    var failedName = startup ? paths[1] : Path.GetFileName(paths[1]);
                    if (!warning.Contains(failedName))
                        throw new Exception("Warning did not identify the corrupt recording");
                    CheckFiles(url, new[]{paths[0], paths[2]});
                    phase = 2;
                    Drop(form, flags, paths[3]);
                    return;
                }

                CheckFiles(url, mixed ? new[]{paths[0], paths[2], paths[3]} : paths);
                passed = true;
                timer.Stop();
                form.Close();
            } catch (Exception ex) {
                Console.WriteLine("FAIL: " + ex.Message);
                timer.Stop();
                form.Close();
            }
        };
        timer.Start();
        Application.Run(form);
        if (passed && engineExit)
            Console.WriteLine("PASS: the launcher disabled recording loads and browser opening, rejected drops, and showed restart guidance after its engine stopped.");
        else if (passed && lockedVersion)
            Console.WriteLine("PASS: the launcher opened and loaded recordings when VERSION.txt was locked at startup.");
        else if (passed)
            Console.WriteLine(mixed ? "PASS: both valid recordings loaded, warning identified the corrupt file, picker re-enabled and a later drop loaded."
                                    : "PASS: all dropped recordings loaded and the picker re-enabled.");
        return passed ? 0 : 1;
    }
}
