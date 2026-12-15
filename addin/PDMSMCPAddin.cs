// PDMSMCPAddin.cs - optional in-process bridge for the PDMS MCP server.
//
// Loaded by PDMS through <PDMS>\DesignAddins.xml (entry: PDMSMCPAddin).
// It listens on 127.0.0.1:18765 and executes PML in the user's OPEN session.
//
// Build:  build.cmd   (csc.exe v3.5, /platform:x86, .NET 3.5)
// Deploy: deploy.ps1  (copies the DLL, backs up DesignAddins.xml, adds entry)
//
// Protocol: one JSON object per line, one response line.
//   {"op":"ping"}
//   {"op":"status"}
//   {"op":"exec","command":"Q PROJECT","allow_write":false}
// Response: {"ok":true,"output":"...","error":"","elapsed_ms":12}
//
// Threading: the listener runs on a background thread; every PDMS API call is
// marshalled to the UI thread.  A watchdog clicks PDMS's modal Error dialog
// every 2 s, because a failing command otherwise freezes the command queue.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;

using Aveva.ApplicationFramework;
using Aveva.Pdms.Utilities.CommandLine;
using Aveva.Pdms.Utilities.Messaging;

namespace PDMSMCP
{
    public class McpAddin : IAddin
    {
        private TcpListener _listener;
        private Thread _acceptThread;
        private Control _marshal;
        private SynchronizationContext _sctx;
        private volatile bool _running;

        public string Name { get { return "PDMSMCPAddin"; } }
        public string Description { get { return "PDMS MCP live bridge (127.0.0.1)"; } }

        public void Start(ServiceManager serviceManager)
        {
            try
            {
                AddinLog.Write("Start() called, pid=" + System.Diagnostics.Process.GetCurrentProcess().Id);
                _sctx = SynchronizationContext.Current;
                _marshal = new Control();
                IntPtr force = _marshal.Handle; // force handle creation on the UI thread

                int port = AddinConfig.Port;
                _listener = new TcpListener(IPAddress.Loopback, port);
                _listener.Start();
                _running = true;
                _acceptThread = new Thread(AcceptLoop);
                _acceptThread.IsBackground = true;
                _acceptThread.Name = "PDMSMCP-Accept";
                _acceptThread.Start();
                ModalError.StartWatch();
                AddinLog.Write("listening on 127.0.0.1:" + port +
                    (_sctx != null ? " (SynchronizationContext)" : " (Control.Invoke)"));
            }
            catch (Exception ex)
            {
                // an exception in Start() makes PDMS silently skip the addin
                AddinLog.Write("Start FAILED: " + ex);
            }
        }

        public void Stop()
        {
            _running = false;
            try { if (_listener != null) _listener.Stop(); } catch { }
            ModalError.StopWatch();
            AddinLog.Write("Stop()");
        }

        private void AcceptLoop()
        {
            while (_running)
            {
                TcpClient client = null;
                try
                {
                    client = _listener.AcceptTcpClient();
                }
                catch (Exception)
                {
                    if (!_running) break;
                    continue;
                }
                try
                {
                    ThreadPool.QueueUserWorkItem(delegate(object state)
                    {
                        HandleClient((TcpClient)state);
                    }, client);
                }
                catch
                {
                    try { client.Close(); } catch { }
                }
            }
        }

        private void HandleClient(TcpClient client)
        {
            try
            {
                client.ReceiveTimeout = 180000;
                client.SendTimeout = 30000;
                NetworkStream ns = client.GetStream();
                string line = ReadLine(ns, 4 * 1024 * 1024);
                if (line == null) return;

                Dictionary<string, object> req = null;
                try { req = JsonLite.Parse(line) as Dictionary<string, object>; }
                catch (Exception ex) { WriteReply(ns, false, "", "JSON 解析失败: " + ex.Message, 0); return; }
                if (req == null) { WriteReply(ns, false, "", "请求必须是 JSON 对象", 0); return; }

                if (AddinConfig.Token.Length > 0)
                {
                    string token = JsonLite.Str(req, "token");
                    if (token != AddinConfig.Token)
                    {
                        WriteReply(ns, false, "", "token 不匹配", 0);
                        return;
                    }
                }

                string op = (JsonLite.Str(req, "op") ?? "").ToLowerInvariant();
                if (op == "ping")
                {
                    WriteReply(ns, true, "pong", "", 0);
                    return;
                }
                if (op == "status")
                {
                    string info = "pid=" + System.Diagnostics.Process.GetCurrentProcess().Id +
                        " module=" + System.Diagnostics.Process.GetCurrentProcess().ProcessName;
                    WriteReply(ns, true, info, "", 0);
                    return;
                }
                if (op != "exec")
                {
                    WriteReply(ns, false, "", "未知 op: " + op, 0);
                    return;
                }

                string command = JsonLite.Str(req, "command") ?? "";
                string mode = (JsonLite.Str(req, "mode") ?? "pdms").ToLowerInvariant();
                bool allowWrite = false;
                object aw = JsonLite.Get(req, "allow_write");
                if (aw is bool) allowWrite = (bool)aw;
                else if (aw is long) allowWrite = ((long)aw) != 0;

                DateTime t0 = DateTime.Now;
                string output, error;
                string before = ConsoleCapture.ReadOutput();
                bool ok = RunOnUiThread(command, mode, allowWrite, out output, out error);
                string after = ConsoleCapture.ReadOutput();
                string delta = ConsoleCapture.Delta(before, after);
                if (!string.IsNullOrEmpty(delta))
                    output = delta;
                int ms = (int)(DateTime.Now - t0).TotalMilliseconds;
                WriteReply(ns, ok, output, error, ms);
            }
            catch (Exception ex)
            {
                AddinLog.Write("HandleClient failed: " + ex);
            }
            finally
            {
                try { client.Close(); } catch { }
            }
        }

        private static string ReadLine(NetworkStream ns, int max)
        {
            MemoryStream ms = new MemoryStream();
            byte[] one = new byte[1];
            while (ms.Length < max)
            {
                int n = ns.Read(one, 0, 1);
                if (n <= 0) break;
                if (one[0] == (byte)'\n') break;
                if (one[0] != (byte)'\r') ms.WriteByte(one[0]);
            }
            if (ms.Length == 0) return null;
            return Encoding.UTF8.GetString(ms.ToArray());
        }

        private static void WriteReply(NetworkStream ns, bool ok, string output,
            string error, int elapsedMs)
        {
            Dictionary<string, object> resp = new Dictionary<string, object>();
            resp["ok"] = ok;
            resp["output"] = output ?? "";
            resp["error"] = error ?? "";
            resp["elapsed_ms"] = (long)elapsedMs;
            byte[] data = Encoding.UTF8.GetBytes(JsonLite.Write(resp) + "\n");
            ns.Write(data, 0, data.Length);
            ns.Flush();
        }

        private bool RunOnUiThread(string command, string mode, bool allowWrite,
            out string output, out string error)
        {
            string outText = "";
            string errText = "";
            bool ok = false;
            MethodInvoker action = delegate
            {
                ok = PmlRunner.Run(command, mode, allowWrite, out outText, out errText);
            };
            if (_sctx != null)
                _sctx.Send(delegate(object state) { action(); }, null);
            else
                _marshal.Invoke(action);
            output = outText;
            error = errText;
            return ok;
        }
    }

    // ---------------------------------------------------------------- runner

    public static class PmlRunner
    {
        private static readonly string[] ControlPrefixes = new string[]
        {
            "DO ", "ENDDO", "IF ", "ELSE", "ELSEIF", "ENDIF", "HANDLE",
            "ENDHANDLE", "SKIP", "RETURN", "BREAK", "CONTINUE", "--",
        };
        private static readonly string[] ReadPrefixes = new string[]
        {
            "Q ", "QUERY ", "SHOW ", "LIST ", "$P ",
        };
        private static readonly string[] MutatingCalls = new string[]
        {
            ".DELETE(", ".CREATE(", ".MODIFY(", ".SET(", ".UNCLAIM(", ".CLAIM(",
            ".PURGE(", ".EXPUNGE(", ".ADD(", ".REMOVE(",
        };

        private static bool StartsWithAny(string u, string[] prefixes)
        {
            foreach (string p in prefixes)
                if (u.StartsWith(p, StringComparison.Ordinal)) return true;
            return false;
        }

        private static bool HasMutatingCall(string u)
        {
            foreach (string p in MutatingCalls)
                if (u.IndexOf(p, StringComparison.Ordinal) >= 0) return true;
            return false;
        }

        private static bool LooksLikeWrite(string line)
        {
            string u = line.Trim().ToUpperInvariant();
            if (u.Length == 0) return false;
            if (StartsWithAny(u, ReadPrefixes)) return false;
            if (StartsWithAny(u, ControlPrefixes) || u.StartsWith("!"))
                return HasMutatingCall(u);
            return true;
        }

        private static string ErrorText(PdmsMessage msg)
        {
            if (msg == null) return "";
            try
            {
                string t = msg.MessageText();
                if (!string.IsNullOrEmpty(t)) return t.Trim();
            }
            catch { }
            try
            {
                string t2 = msg.ToString();
                if (!string.IsNullOrEmpty(t2) && t2.IndexOf("PdmsMessageImpl") < 0)
                    return t2.Trim();
            }
            catch { }
            return "";
        }

        public static bool Run(string command, string mode, bool allowWrite,
            out string output, out string error)
        {
            output = "";
            error = "";
            if (command == null) return true;
            string[] lines = command.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n');
            StringBuilder sb = new StringBuilder();
            foreach (string raw in lines)
            {
                string line = raw.Trim();
                if (line.Length == 0) continue;
                string u = line.ToUpperInvariant();
                if (u == "QUIT" || u == "FINISH")
                {
                    error = "QUIT/FINISH 由 MCP 会话管理器接管，不允许直接执行。";
                    return false;
                }
                if (!allowWrite && LooksLikeWrite(line))
                {
                    error = "只读模式拦截了可能修改数据的语句：" + line;
                    return false;
                }
                try
                {
                    Command c = Command.CreateCommand(line);
                    bool ok;
                    switch (mode)
                    {
                        case "run": ok = c.Run(); break;
                        case "current": ok = c.RunInCurrentScope(); break;
                        case "currentpdms": ok = c.RunInCurrentScopeInPdms(); break;
                        default: ok = c.RunInPdms(); break;
                    }
                    string res = null;
                    try { res = c.Result; } catch { }
                    if (!string.IsNullOrEmpty(res))
                        sb.AppendLine(res.Trim());
                    if (!ok)
                    {
                        string err = ErrorText(c.Error);
                        ModalError.TryDismiss();
                        if (string.IsNullOrEmpty(err))
                            err = "命令未被执行（PDMS 返回失败，无详细消息）";
                        error = err;
                        output = sb.ToString().Trim();
                        return false;
                    }
                }
                catch (Exception ex)
                {
                    error = ex.Message;
                    output = sb.ToString().Trim();
                    return false;
                }
            }
            output = sb.ToString().Trim();
            return true;
        }
    }

    // ---------------------------------------------------------------- config

    public static class AddinConfig
    {
        private static int _port = -1;
        private static string _token;

        private static string BaseDir()
        {
            try { return Path.GetDirectoryName(typeof(AddinConfig).Assembly.Location); }
            catch { return Environment.CurrentDirectory; }
        }

        public static int Port
        {
            get
            {
                if (_port > 0) return _port;
                _port = 18765;
                try
                {
                    string env = Environment.GetEnvironmentVariable("PDMS_MCP_LIVE_PORT");
                    int p;
                    if (!string.IsNullOrEmpty(env) && int.TryParse(env, out p) && p > 0)
                        _port = p;
                }
                catch { }
                return _port;
            }
        }

        public static string Token
        {
            get
            {
                if (_token != null) return _token;
                _token = "";
                try
                {
                    string env = Environment.GetEnvironmentVariable("PDMS_MCP_LIVE_TOKEN");
                    if (!string.IsNullOrEmpty(env)) { _token = env; return _token; }
                    string f = Path.Combine(BaseDir(), "PDMSMCPAddin.token");
                    if (File.Exists(f)) _token = File.ReadAllText(f).Trim();
                }
                catch { }
                return _token;
            }
        }
    }

    // ------------------------------------------------------------------- log

    public static class AddinLog
    {
        private static readonly object Gate = new object();
        private static string _path;

        private static string PathName
        {
            get
            {
                if (_path != null) return _path;
                try
                {
                    string dir = Environment.GetEnvironmentVariable("TEMP") ??
                        Environment.GetEnvironmentVariable("TMP") ?? ".";
                    _path = Path.Combine(dir, "pdms_mcp_addin.log");
                }
                catch { _path = "pdms_mcp_addin.log"; }
                return _path;
            }
        }

        public static void Write(string message)
        {
            try
            {
                lock (Gate)
                {
                    File.AppendAllText(PathName,
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff") + " " + message +
                        Environment.NewLine, Encoding.UTF8);
                }
            }
            catch { }
        }
    }

    // --------------------------------------------------------- modal watchdog

    public static class ModalError
    {
        private delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);

        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool EnumChildWindows(IntPtr hWnd, EnumProc cb, IntPtr lParam);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern int GetWindowTextW(IntPtr hWnd, StringBuilder s, int max);
        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern int GetClassNameW(IntPtr hWnd, StringBuilder s, int max);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool IsWindowVisible(IntPtr hWnd);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern IntPtr SendMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);

        private const uint BM_CLICK = 0x00F5;

        public static string TryDismiss()
        {
            try
            {
                uint me = (uint)System.Diagnostics.Process.GetCurrentProcess().Id;
                IntPtr dlg = IntPtr.Zero;
                IntPtr ok = IntPtr.Zero;
                string title = null;
                string body = "";
                EnumWindows(delegate(IntPtr h, IntPtr l)
                {
                    if (!IsWindowVisible(h)) return true;
                    uint pid;
                    GetWindowThreadProcessId(h, out pid);
                    if (pid != me) return true;
                    StringBuilder t = new StringBuilder(128);
                    GetWindowTextW(h, t, 128);
                    string text = t.ToString().Trim();
                    if (!IsErrorDialog(text)) return true;
                    dlg = h;
                    title = text;
                    EnumChildWindows(h, delegate(IntPtr ch, IntPtr l2)
                    {
                        StringBuilder cls = new StringBuilder(128);
                        GetClassNameW(ch, cls, 128);
                        StringBuilder ct = new StringBuilder(1024);
                        GetWindowTextW(ch, ct, 1024);
                        string clsName = cls.ToString();
                        string txt = ct.ToString().Trim();
                        if (clsName.IndexOf("BUTTON", StringComparison.OrdinalIgnoreCase) >= 0 &&
                            txt.Equals("OK", StringComparison.OrdinalIgnoreCase))
                        {
                            ok = ch;
                            return true;
                        }
                        if (txt.Length > 0 &&
                            (clsName.IndexOf("STATIC", StringComparison.OrdinalIgnoreCase) >= 0 ||
                             clsName.IndexOf("EDIT", StringComparison.OrdinalIgnoreCase) >= 0))
                        {
                            if (body.Length < 1500) body += "[" + txt + "] ";
                        }
                        return true;
                    }, IntPtr.Zero);
                    return false;
                }, IntPtr.Zero);
                if (dlg == IntPtr.Zero) return null;
                if (ok == IntPtr.Zero) return title;
                SendMessage(ok, BM_CLICK, IntPtr.Zero, IntPtr.Zero);
                AddinLog.Write("dismissed modal dialog: '" + title + "' body=" + body);
                return title;
            }
            catch (Exception ex)
            {
                AddinLog.Write("modal dismiss failed: " + ex.Message);
                return null;
            }
        }

        private static volatile bool _watch;
        private static Thread _thread;

        public static void StartWatch()
        {
            if (_watch) return;
            _watch = true;
            _thread = new Thread((ThreadStart)delegate
            {
                while (_watch)
                {
                    try { TryDismiss(); } catch { }
                    try { Thread.Sleep(2000); } catch { }
                }
            });
            _thread.IsBackground = true;
            _thread.Name = "PDMSMCP-ModalWatch";
            _thread.Start();
            AddinLog.Write("modal watchdog started");
        }

        public static void StopWatch()
        {
            _watch = false;
            AddinLog.Write("modal watchdog stopped");
        }

        private static bool IsErrorDialog(string title)
        {
            if (string.IsNullOrEmpty(title)) return false;
            string t = title.ToLowerInvariant();
            return t == "error" || t == "warning" || t == "pml error" ||
                t.IndexOf("error", StringComparison.Ordinal) >= 0;
        }
    }

    // -------------------------------------------------------- console capture

    // The PDMS command window keeps its output in a visible WindowsForms EDIT
    // control.  Reading it before/after a command gives the console text that
    // Command.Result does not expose for Q commands.
    public static class ConsoleCapture
    {
        private delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);

        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool EnumChildWindows(IntPtr hWnd, EnumProc cb, IntPtr lParam);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool IsWindowVisible(IntPtr hWnd);
        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern int GetClassNameW(IntPtr hWnd, StringBuilder s, int max);
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        private static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern IntPtr SendMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);
        [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern IntPtr SendMessage(IntPtr hWnd, uint msg, IntPtr wParam, StringBuilder lParam);

        [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
        private struct RECT { public int Left, Top, Right, Bottom; }

        private const uint WM_GETTEXT = 0x000D;
        private const uint WM_GETTEXTLENGTH = 0x000E;

        public static string ReadOutput()
        {
            try
            {
                uint me = (uint)System.Diagnostics.Process.GetCurrentProcess().Id;
                IntPtr best = IntPtr.Zero;
                long bestArea = -1;
                int bestLen = -1;

                EnumWindows(delegate(IntPtr h, IntPtr l)
                {
                    uint pid;
                    GetWindowThreadProcessId(h, out pid);
                    if (pid != me) return true;
                    EnumChildWindows(h, delegate(IntPtr ch, IntPtr l2)
                    {
                        if (!IsWindowVisible(ch)) return true;
                        StringBuilder cls = new StringBuilder(128);
                        GetClassNameW(ch, cls, 128);
                        string c = cls.ToString();
                        if (c.IndexOf("EDIT", StringComparison.OrdinalIgnoreCase) < 0 &&
                            c.IndexOf("RICHEDIT", StringComparison.OrdinalIgnoreCase) < 0)
                            return true;
                        int len = (int)SendMessage(ch, WM_GETTEXTLENGTH, IntPtr.Zero, IntPtr.Zero);
                        if (len <= 0) return true;
                        RECT r;
                        if (!GetWindowRect(ch, out r)) return true;
                        long area = (long)(r.Right - r.Left) * (r.Bottom - r.Top);
                        // the output pane is the biggest EDIT with text; the
                        // command input is a small EDIT
                        if (area > bestArea || (area == bestArea && len > bestLen))
                        {
                            bestArea = area;
                            bestLen = len;
                            best = ch;
                        }
                        return true;
                    }, IntPtr.Zero);
                    return true;
                }, IntPtr.Zero);

                if (best == IntPtr.Zero) return null;
                int n = (int)SendMessage(best, WM_GETTEXTLENGTH, IntPtr.Zero, IntPtr.Zero);
                if (n <= 0) return "";
                StringBuilder sb = new StringBuilder(n + 1);
                SendMessage(best, WM_GETTEXT, (IntPtr)(n + 1), sb);
                return sb.ToString();
            }
            catch (Exception ex)
            {
                AddinLog.Write("console capture failed: " + ex.Message);
                return null;
            }
        }

        public static string Delta(string before, string after)
        {
            if (string.IsNullOrEmpty(after)) return "";
            if (string.IsNullOrEmpty(before)) return after.Trim();
            if (after.StartsWith(before, StringComparison.Ordinal))
                return after.Substring(before.Length).Trim();
            // the pane wrapped/truncated: the new text is at the tail
            int n = Math.Min(after.Length, 8000);
            return after.Substring(after.Length - n).Trim();
        }
    }

    // ---------------------------------------------------------------- JsonLite

    public static class JsonLite
    {
        public static object Parse(string json)
        {
            if (json == null) return null;
            int i = 0;
            object v = ParseValue(json, ref i);
            SkipWs(json, ref i);
            return v;
        }

        public static string Str(Dictionary<string, object> d, string key)
        {
            if (d == null || key == null) return null;
            object v;
            if (!d.TryGetValue(key, out v)) return null;
            return v as string;
        }

        public static object Get(Dictionary<string, object> d, string key)
        {
            if (d == null || key == null) return null;
            object v;
            return d.TryGetValue(key, out v) ? v : null;
        }

        private static void SkipWs(string s, ref int i)
        {
            while (i < s.Length)
            {
                char c = s[i];
                if (c == ' ' || c == '\t' || c == '\r' || c == '\n') i++;
                else break;
            }
        }

        private static object ParseValue(string s, ref int i)
        {
            SkipWs(s, ref i);
            if (i >= s.Length) throw new FormatException("unexpected end of json");
            char c = s[i];
            if (c == '{') return ParseObj(s, ref i);
            if (c == '[') return ParseArr(s, ref i);
            if (c == '"') return ParseStr(s, ref i);
            if (c == 't') { Expect(s, ref i, "true"); return (object)true; }
            if (c == 'f') { Expect(s, ref i, "false"); return (object)false; }
            if (c == 'n') { Expect(s, ref i, "null"); return null; }
            return ParseNum(s, ref i);
        }

        private static void Expect(string s, ref int i, string lit)
        {
            if (string.CompareOrdinal(s, i, lit, 0, lit.Length) != 0)
                throw new FormatException("bad literal at " + i);
            i += lit.Length;
        }

        private static Dictionary<string, object> ParseObj(string s, ref int i)
        {
            Dictionary<string, object> d = new Dictionary<string, object>();
            i++;
            SkipWs(s, ref i);
            if (i < s.Length && s[i] == '}') { i++; return d; }
            while (true)
            {
                SkipWs(s, ref i);
                if (i >= s.Length || s[i] != '"') throw new FormatException("bad object key at " + i);
                string k = ParseStr(s, ref i);
                SkipWs(s, ref i);
                if (i >= s.Length || s[i] != ':') throw new FormatException("bad object at " + i);
                i++;
                d[k] = ParseValue(s, ref i);
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == '}') { i++; return d; }
                throw new FormatException("bad object at " + i);
            }
        }

        private static List<object> ParseArr(string s, ref int i)
        {
            List<object> list = new List<object>();
            i++;
            SkipWs(s, ref i);
            if (i < s.Length && s[i] == ']') { i++; return list; }
            while (true)
            {
                list.Add(ParseValue(s, ref i));
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == ']') { i++; return list; }
                throw new FormatException("bad array at " + i);
            }
        }

        private static string ParseStr(string s, ref int i)
        {
            StringBuilder sb = new StringBuilder();
            i++;
            while (i < s.Length)
            {
                char c = s[i++];
                if (c == '"') return sb.ToString();
                if (c == '\\')
                {
                    if (i >= s.Length) break;
                    char e = s[i++];
                    switch (e)
                    {
                        case '"': sb.Append('"'); break;
                        case '\\': sb.Append('\\'); break;
                        case '/': sb.Append('/'); break;
                        case 'b': sb.Append('\b'); break;
                        case 'f': sb.Append('\f'); break;
                        case 'n': sb.Append('\n'); break;
                        case 'r': sb.Append('\r'); break;
                        case 't': sb.Append('\t'); break;
                        case 'u':
                            if (i + 4 > s.Length) throw new FormatException("bad \\u escape");
                            sb.Append((char)Convert.ToInt32(s.Substring(i, 4), 16));
                            i += 4;
                            break;
                        default: sb.Append(e); break;
                    }
                }
                else sb.Append(c);
            }
            throw new FormatException("unterminated string");
        }

        private static object ParseNum(string s, ref int i)
        {
            int start = i;
            while (i < s.Length)
            {
                char c = s[i];
                if ((c >= '0' && c <= '9') || c == '-' || c == '+' || c == '.' ||
                    c == 'e' || c == 'E') i++;
                else break;
            }
            string tok = s.Substring(start, i - start);
            if (tok.Length == 0) throw new FormatException("bad number at " + start);
            if (tok.IndexOfAny(new char[] { '.', 'e', 'E' }) < 0)
            {
                long l;
                if (long.TryParse(tok, NumberStyles.Integer, CultureInfo.InvariantCulture, out l))
                    return (object)l;
            }
            double d;
            if (double.TryParse(tok, NumberStyles.Float, CultureInfo.InvariantCulture, out d))
                return (object)d;
            throw new FormatException("bad number '" + tok + "'");
        }

        public static string Write(object o)
        {
            StringBuilder sb = new StringBuilder();
            WriteValue(sb, o);
            return sb.ToString();
        }

        private static void WriteValue(StringBuilder sb, object o)
        {
            if (o == null) { sb.Append("null"); return; }
            if (o is string) { WriteStr(sb, (string)o); return; }
            if (o is bool) { sb.Append((bool)o ? "true" : "false"); return; }
            if (o is double)
            {
                sb.Append(((double)o).ToString("R", CultureInfo.InvariantCulture));
                return;
            }
            if (o is float)
            {
                sb.Append(((float)o).ToString("R", CultureInfo.InvariantCulture));
                return;
            }
            if (o is long || o is int || o is short || o is byte)
            {
                sb.Append(Convert.ToString(o, CultureInfo.InvariantCulture));
                return;
            }
            Dictionary<string, object> dict = o as Dictionary<string, object>;
            if (dict != null)
            {
                sb.Append('{');
                bool first = true;
                foreach (KeyValuePair<string, object> kv in dict)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    WriteStr(sb, kv.Key);
                    sb.Append(':');
                    WriteValue(sb, kv.Value);
                }
                sb.Append('}');
                return;
            }
            List<object> list = o as List<object>;
            if (list != null)
            {
                sb.Append('[');
                for (int i = 0; i < list.Count; i++)
                {
                    if (i > 0) sb.Append(',');
                    WriteValue(sb, list[i]);
                }
                sb.Append(']');
                return;
            }
            WriteStr(sb, o.ToString());
        }

        private static void WriteStr(StringBuilder sb, string s)
        {
            sb.Append('"');
            for (int i = 0; i < s.Length; i++)
            {
                char c = s[i];
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\b': sb.Append("\\b"); break;
                    case '\f': sb.Append("\\f"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < ' ') sb.Append("\\u").Append(((int)c).ToString("x4"));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
        }
    }
}
