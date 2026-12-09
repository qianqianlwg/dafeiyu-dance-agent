using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Microsoft.Win32;
using Microsoft.Web.WebView2.Core;

internal static class Desktop
{
    internal static readonly string Root = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
    internal static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };
    internal static readonly HttpClient Http = new HttpClient(new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false }) { Timeout = TimeSpan.FromSeconds(4) };
    internal static readonly HashSet<string> Finished = new HashSet<string>("ready failed unknown interrupted trial-draft".Split(' '));
    internal static string Origin(bool qa) { return "http://127.0.0.1:" + (qa ? "18832" : "18792"); }
    internal static Dictionary<string, object> Map(object obj) { return obj as Dictionary<string, object> ?? new Dictionary<string, object>(); }
    internal static object Field(object obj, string key) { object value; return Map(obj).TryGetValue(key, out value) ? value : null; }
    internal static string Text(object obj, string key) { return Convert.ToString(Field(obj, key)); }
    internal static bool Flag(object obj, string key) { return object.Equals(Field(obj, key), true); }
    internal static async Task<object> Get(string url)
    {
        try { return Json.DeserializeObject(await Http.GetStringAsync(url)); }
        catch (HttpRequestException) { return null; }
        catch (TaskCanceledException) { return null; }
        catch (InvalidOperationException) { return null; }
        catch (ArgumentException) { return null; }
    }
    [STAThread] static void Main(string[] args)
    {
        var qa = args.Contains("--qa");
        var smoke = Array.IndexOf(args, "--smoke-stage");
        var shot = Array.IndexOf(args, "--smoke-manager");
        var app = new Application();
        app.ShutdownMode = ShutdownMode.OnLastWindowClose;
        if (qa && smoke >= 0 && smoke + 1 < args.Length) {
            var output = args[smoke + 1];
            var win = new StageWindow("http://127.0.0.1:18839", Path.Combine(Root, "runtime", "desktop", "qa-smoke"), false, true);
            var verifying = false;
            win.Ready += async delegate {
                if (verifying) return; verifying = true;
                var passed = false; var detail = "";
                try {
                    var deadline = DateTime.UtcNow.AddSeconds(105);
                    var played = false;
                    while (DateTime.UtcNow < deadline) {
                        var raw = await win.View.ExecuteScriptAsync("(() => { const e = document.getElementById('enable'); if(e && !e.hidden && !e.disabled && e.textContent.includes('启用')) e.click(); return {mode:document.body.dataset.mode, canvas:!!document.querySelector('#scene canvas'), editor: !document.getElementById('reef-edit-controls').hidden}; })()");
                        var snapshot = Json.DeserializeObject(raw);
                        if (Flag(snapshot, "editor")) throw new InvalidOperationException("Editor visible in capture window");
                        var now = await Get("http://127.0.0.1:18839/api/state");
                        var at = Field(Field(now, "clock"), "at");
                        if (!played && Flag(snapshot, "canvas") && Text(snapshot, "mode") == "dance" && Convert.ToDouble(at) > 1) {
                            using (var png = File.Create(Path.ChangeExtension(output, ".png")))
                                await win.View.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, png);
                            played = true;
                        }
                        if (played && now != null && Field(now, "current") == null && Flag(snapshot, "canvas") && Text(snapshot, "mode") == "idle") { passed = true; break; }
                        await Task.Delay(300);
                    }
                    if (!passed) detail = played ? "Dance did not return to idle" : "No rendered dance with progressing audio";
                } catch (Exception e) { detail = e.Message; }
                File.WriteAllText(output, Json.Serialize(new { passed = passed, detail = detail }), Encoding.UTF8);
                app.Shutdown(passed ? 0 : 1);
            };
            var timeout = new DispatcherTimer { Interval = TimeSpan.FromSeconds(125) };
            timeout.Tick += delegate { File.WriteAllText(output, "{\"passed\":false,\"detail\":\"Window startup exceeded deadline\"}"); app.Shutdown(1); };
            timeout.Start(); app.Run(win); return;
        }
        bool first;
        var instanceName = qa ? "Local\\BigFishManagerQA" : "Local\\BigFishManager";
        using (var mutex = new Mutex(true, instanceName, out first))
        using (var wake = new EventWaitHandle(false, EventResetMode.AutoReset, instanceName + "Activate")) {
            if (!first) { wake.Set(); return; }
            var win = new ManagerWindow(qa, qa && shot >= 0);
            if (qa && shot >= 0 && shot + 1 < args.Length) {
                var file = args[shot + 1];
                win.ContentRendered += async delegate {
                    await Task.Delay(3000);
                    try {
                        var scale = PresentationSource.FromVisual(win).CompositionTarget.TransformToDevice;
                        var image = new RenderTargetBitmap((int)(win.ActualWidth * scale.M11), (int)(win.ActualHeight * scale.M22), 96 * scale.M11, 96 * scale.M22, PixelFormats.Pbgra32);
                        image.Render(win); var encoder = new PngBitmapEncoder(); encoder.Frames.Add(BitmapFrame.Create(image));
                        using (var stream = File.Create(file)) encoder.Save(stream);
                    } finally { app.Shutdown(); }
                };
            }
            var registration = ThreadPool.RegisterWaitForSingleObject(wake, (state, timedOut) => {
                if (app.Dispatcher.HasShutdownStarted) return;
                app.Dispatcher.BeginInvoke(new Action(delegate {
                    var manager = app.Windows.OfType<ManagerWindow>().FirstOrDefault();
                    if (manager == null) { manager = new ManagerWindow(qa); manager.Show(); }
                    if (manager.WindowState == WindowState.Minimized) manager.WindowState = WindowState.Normal;
                    manager.Activate();
                }));
            }, null, Timeout.Infinite, false);
            try { app.Run(win); } finally { registration.Unregister(null); }
        }
    }
}

internal sealed class ManagerWindow : Window
{
    static readonly Brush Ink = Brush("#172B40"), Gray = Brush("#455A70"), Paper = Brush("#FFFFFF"), Back = Brush("#EAF0F8"), Line = Brush("#D6E1EE"), Blue = Brush("#1F61B0"), Pale = Brush("#E9F3FF"), Red = Brush("#8E3331");
    readonly bool qa;
    readonly string origin, data, danceOrigin, musicOrigin;
    readonly TextBlock directorState, danceState, outputState, roomState, listenerState, musicState, detail, actionState;
    readonly List<Button> actionButtons = new List<Button>();
    readonly Button resumeStage;
    readonly DispatcherTimer timer;
    StageWindow editor;
    static StageWindow FindCapture() { return Application.Current.Windows.OfType<StageWindow>().FirstOrDefault(window => !window.IsEditor); }
    bool acting, updating;
    object lastState;
    string partnerPath;
    public ManagerWindow(bool qaMode, bool smoke = false)
    {
        qa = qaMode; origin = smoke ? "http://127.0.0.1:18839" : Desktop.Origin(qa);
        danceOrigin = "http://127.0.0.1:" + (smoke ? "18840" : qa ? "18831" : "18790");
        musicOrigin = "http://127.0.0.1:" + (smoke ? "18841" : qa ? "18830" : "18771");
        data = Path.Combine(Desktop.Root,"runtime","desktop",qa ? "qa" : "formal");
        partnerPath = ReadPartner();
        Title = qa ? "大肥鱼 · 后台管理（隔离测试）" : "大肥鱼 · 后台管理";
        Width = 815; Height = 630; MinWidth = 685; MinHeight = 505;
        Background = Back; FontFamily = new FontFamily("Microsoft YaHei UI, Segoe UI");
        WindowStartupLocation = WindowStartupLocation.CenterScreen;
        var contents = new StackPanel { Margin = new Thickness(27, 22, 27, 17) };
        Content = new ScrollViewer { Content = contents, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled };
        var top = new DockPanel { LastChildFill = true };
        var logo = new Border { Background = Blue, CornerRadius = new CornerRadius(12), Width = 49, Height = 49, Margin = new Thickness(0, 0, 14, 0) };
        var glyph = TextBlock("◈", 29, Paper); glyph.HorizontalAlignment = HorizontalAlignment.Center; glyph.VerticalAlignment = VerticalAlignment.Center; logo.Child = glyph;
        DockPanel.SetDock(logo,Dock.Left); top.Children.Add(logo);
        var header = new StackPanel(); header.Children.Add(TextBlock("大肥鱼 · 后台管理", 25, Ink, true));
        header.Children.Add(TextBlock(qa ? "隔离测试实例 · 不接入正式直播" : "本机服务控制  /  独立采集窗口", 12, Gray));
        top.Children.Add(header); contents.Children.Add(top);
        contents.Children.Add(Section("服务管理"));
        var service = Card(contents);
        directorState = ServiceRow(service, "直播后台", "节目单、观众输出与弹幕", "Director");
        danceState = ServiceRow(service, "编舞测试台", "本机编舞与取歌", "Dance");
        musicState = TextBlock("正在检查内置取歌后台…", 11, Gray);
        musicState.Margin = new Thickness(0, 7, 0, 1); service.Children.Add(musicState);
        contents.Children.Add(Section("观众输出与直播状态"));
        var output = Card(contents);
        outputState = TextBlock("正在读取观众输出状态…", 15, Ink, true); output.Children.Add(outputState);
        var actions = new WrapPanel { Margin = new Thickness(0, 6, 0, 6) };
        actions.Children.Add(Button("打开采集窗口", delegate { OpenStage(false); }, true));
        actions.Children.Add(Button("编辑观众画面", delegate { OpenStage(true); }));
        resumeStage = Button("恢复舞台", async delegate { await Control("resume"); }); actions.Children.Add(resumeStage);
        resumeStage.Visibility = Visibility.Collapsed;
        output.Children.Add(actions);
        var liveRow = new DockPanel();
        var dy = Button("打开直播伴侣 ↗", delegate { OpenPartner(); }); DockPanel.SetDock(dy, Dock.Right); liveRow.Children.Add(dy);
        var lines = new StackPanel(); roomState = TextBlock("抖音直播 · 等待查询", 12, Gray); listenerState = TextBlock("弹幕监听 · 等待查询", 12, Gray);
        lines.Children.Add(roomState); lines.Children.Add(listenerState); liveRow.Children.Add(lines); output.Children.Add(liveRow);
        var footer = new WrapPanel { Margin = new Thickness(0, 12, 0, 0) };
        footer.Children.Add(Button("一键开播前检查", async delegate { await RunSuite("All", "start"); }, true));
        var close = Button("关闭本机直播套件", async delegate { await RunSuite("All", "stop"); }); close.Foreground = Red; footer.Children.Add(close);
        footer.Children.Add(Button("打开本机日志", delegate { OpenLogs(); })); contents.Children.Add(footer);
        actionState = TextBlock("关本机不等于抖音下播；请在直播伴侣结束推流。", 12, Gray);
        actionState.Margin = new Thickness(0, 5, 0, 0); contents.Children.Add(actionState);
        detail = TextBlock("", 11, Gray);
        var expander = new Expander { Header = "操作详情", Content = detail, Margin = new Thickness(0, 6, 0, 0) }; contents.Children.Add(expander);
        timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(3) };
        timer.Tick += async delegate { await Refresh(); };
        Loaded += async delegate { timer.Start(); await Refresh(); };
        Closed += delegate { timer.Stop(); }; // Closing the manager window does not stop any service.
    }
    static SolidColorBrush Brush(string rgb) { return new SolidColorBrush((Color)ColorConverter.ConvertFromString(rgb)); }
    static TextBlock TextBlock(string text, double size, Brush fg, bool strong = false)
    {
        return new TextBlock { Text = text, FontSize = size, Foreground = fg, TextWrapping = TextWrapping.Wrap,
            FontWeight = strong ? FontWeights.SemiBold : FontWeights.Normal, Margin = new Thickness(0, 2, 0, 2) };
    }
    static TextBlock Section(string text) { var el = TextBlock(text, 13, Gray, true); el.Margin = new Thickness(1, 18, 0, 7); return el; }
    static StackPanel Card(Panel parent)
    {
        var body = new StackPanel(); parent.Children.Add(new Border { Child = body, Background = Paper,
            CornerRadius = new CornerRadius(11), BorderBrush = Line, BorderThickness = new Thickness(1), Padding = new Thickness(14, 9, 14, 9) }); return body;
    }
    Button Button(string text, RoutedEventHandler handler, bool accent = false)
    {
        var btn = new Button { Content = text, Padding = new Thickness(10, 5, 10, 5), Margin = new Thickness(0, 3, 6, 3),
            Background = accent ? Pale : Paper, BorderBrush = Line, Foreground = accent ? Blue : Ink, FontSize = 12, MinHeight = 28 };
        btn.Click += handler; return btn;
    }
    TextBlock ServiceRow(Panel parent, string title, string caption, string scope)
    {
        var row = new DockPanel { Margin = new Thickness(0, 2, 0, 4) };
        var actions = new StackPanel { Orientation = Orientation.Horizontal, VerticalAlignment = VerticalAlignment.Center };
        foreach (var pair in new[] { "start:启动", "restart:重启", "stop:停止" }) {
            var fields = pair.Split(':'); var verb = fields[0];
            var btn = Button(fields[1], async delegate { await RunSuite(scope, verb); });
            actionButtons.Add(btn); actions.Children.Add(btn);
        }
        DockPanel.SetDock(actions, Dock.Right); row.Children.Add(actions);
        var body = new StackPanel(); body.Children.Add(TextBlock(title, 15, Ink, true));
        var status = TextBlock("正在检测 · " + caption, 12, Gray); body.Children.Add(status); row.Children.Add(body); parent.Children.Add(row);
        return status;
    }
    async Task Refresh()
    {
        if (updating) return; updating = true;
        try {
            var director = Desktop.Get(origin + "/api/state");
            var dance = Desktop.Get(danceOrigin + "/api/history");
            var music = Desktop.Get(musicOrigin + "/music/api/ai/index");
            await Task.WhenAll(director, dance, music);
            lastState = director.Result; var s = lastState;
            var hasDance = dance.Result as object[];
            var active = hasDance == null ? 0 : hasDance.Count(task => !Desktop.Finished.Contains(Desktop.Text(task, "status")));
            var room = Desktop.Field(s, "douyin"); var roomStatus = Desktop.Text(room, "status");
            var stage = Desktop.Field(s, "current");
            var liveLabel = roomStatus == "live" ? "直播中" : roomStatus == "offline" ? "未开播" : "状态未知";
            directorState.Text = s == null ? "导演台未响应 · 可能未启动" : Desktop.Flag(s, "hold") ? "服务已就绪 · 舞台已停止" : stage != null ? "播出中 · " + Desktop.Text(stage, "title") : "服务已就绪 · 舞台待机";
            danceState.Text = hasDance == null ? "编舞接口未响应 · 可能未启动" : active > 0 ? active + " 个编舞任务未完成  /  当前与直播共享后台" : "服务已就绪 · 当前与直播共享后台";
            musicState.Text = music.Result == null ? "内置取歌 · 接口未响应" : "内置取歌 · 已就绪";
            roomState.Text = "抖音直播 · " + liveLabel;
            var link = Desktop.Text(room, "connection");
            listenerState.Text = "弹幕监听 · " + (link == "connected" ? "已连接" : link == "connecting" ? "连接中" : link == "waiting" ? "等待开播" : "未确认连接");
            var ownsOutput = FindCapture() != null;
            outputState.Text = s == null ? "导演台未连接" : Desktop.Flag(s, "output") ? (ownsOutput ? "输出已启用 · 核对直播伴侣采集源" : "已有输出连接 · 可能是其他采集窗口") : ownsOutput ? "采集窗口已打开 · 等待启用输出" : "观众输出未启用";
            resumeStage.Visibility = Desktop.Flag(s, "hold") ? Visibility.Visible : Visibility.Collapsed;
            resumeStage.IsEnabled = !acting;
        } finally { updating = false; }
    }
    string ReadPartner()
    {
        try { return File.ReadAllText(Path.Combine(data,"partner.path")).Trim(); } catch (IOException) { return ""; } catch (UnauthorizedAccessException) { return ""; }
    }
    void OpenPartner()
    {
        try {
            if (string.IsNullOrWhiteSpace(partnerPath) || !Path.IsPathRooted(partnerPath) || !File.Exists(partnerPath)) {
                var picker = new OpenFileDialog { Title = "选择抖音直播伴侣程序（只打开，不开始直播）", Filter = "Windows 程序 (*.exe)|*.exe", CheckFileExists = true };
                if (picker.ShowDialog(this) != true) return;
                partnerPath = picker.FileName; Directory.CreateDirectory(data); File.WriteAllText(Path.Combine(data,"partner.path"),partnerPath);
            }
            Process.Start(new ProcessStartInfo(partnerPath) { UseShellExecute = true });
        } catch (Exception ex) { ShowIssue("未能打开直播伴侣。", ex.Message); }
    }
    void OpenLogs()
    {
        try {
            var path = Path.Combine(Desktop.Root, "runtime", qa ? "suite-qa\\suite-logs" : "suite-logs");
            Directory.CreateDirectory(path); Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
        } catch (Exception ex) { ShowIssue("未能打开日志目录。", ex.Message); }
    }
    void OpenStage(bool editing)
    {
        if (acting) return;
        var existing = editing ? editor : FindCapture();
        if (existing != null) { existing.Activate(); return; }
        if (lastState == null) { ShowIssue("请先启动直播后台。", "采集窗口只访问本机导演台。" ); return; }
        var win = new StageWindow(origin, data, editing);
        if (editing) { editor = win; win.Owner = this; }
        win.Closed += async delegate { if (editing) editor = null; if (IsLoaded) await Refresh(); };
        win.Show();
    }
    async Task<bool> Control(string action)
    {
        if (acting) return false;
        var ok = false;
        try {
            SetBusy(true);
            var session = await Desktop.Get(origin + "/api/session");
            var key = Desktop.Text(session, "token");
            if (string.IsNullOrEmpty(key)) throw new InvalidOperationException("导演台未返回本机操作凭据。");
            using (var request = new HttpRequestMessage(HttpMethod.Post, origin + "/api/control")) {
                request.Headers.Add("Origin",origin); request.Headers.Add("X-Live-Key",key);
                request.Content = new StringContent(Desktop.Json.Serialize(new { action = action }), Encoding.UTF8, "application/json");
                using (var result = await Desktop.Http.SendAsync(request)) {
                    if (!result.IsSuccessStatusCode) throw new InvalidOperationException("导演台未接受控场请求。");
                }
            }
            actionState.Text = "舞台已恢复。";
            ok = true;
        } catch (Exception ex) { ShowIssue("操作未完成。", ex.Message); }
        finally { SetBusy(false); }
        await Refresh(); return ok;
    }
    void SetBusy(bool state) { acting = state; foreach (var b in actionButtons) b.IsEnabled = !state; resumeStage.IsEnabled = !state; }
    void ShowIssue(string summary, string details) { actionState.Text = summary; detail.Text = details; }
    async Task RunSuite(string scope, string action)
    {
        if (acting) return;
        if (action == "restart" && (scope == "All" || scope == "Director") && FindCapture() != null) {
            ShowIssue("重启前请关闭采集窗口。", "如果是下播后收工，直接用「关闭本机直播套件」。"); return;
        }
        if (action == "stop" && MessageBox.Show(this, scope == "All" ? "关闭导演台、编舞与取歌后台，并结束本机画面和声音？这不会结束抖音推流。" : scope == "Director" ? "关闭导演台，并结束本机画面和声音？这不会结束抖音推流。" : "确认停止编舞后台？", "关停确认", MessageBoxButton.YesNo, MessageBoxImage.Warning) != MessageBoxResult.Yes) return;
        try {
            SetBusy(true); actionState.Text = "正在核对服务归属和运行状态…"; detail.Text = "";
            var result = await System.Threading.Tasks.Task.Run(() => InvokeLauncher(scope,action));
            if (result.Item1 != 0) {
                var output = result.Item2;
                var message = output.IndexOf("still a dependency",StringComparison.OrdinalIgnoreCase) >= 0 ? "编舞后台仍被导演台使用；请先关停导演台。" :
                    output.IndexOf("room is live",StringComparison.OrdinalIgnoreCase) >= 0 ? "抖音仍在直播。请在直播伴侣下播后再关闭。" :
                    output.IndexOf("room status is unknown",StringComparison.OrdinalIgnoreCase) >= 0 ? "尚未确认抖音已下播，未关停。" :
                    output.IndexOf("capture is still enabled",StringComparison.OrdinalIgnoreCase) >= 0 ? "仍有采集连接，未执行重启。" :
                    output.IndexOf("not confirmed offline",StringComparison.OrdinalIgnoreCase) >= 0 ? "导演台还没有安全停下来，请查看详情。" :
                    output.IndexOf("job is active",StringComparison.OrdinalIgnoreCase) >= 0 ? "还有编舞任务在运行，未关停。" :
                    output.IndexOf("occupied",StringComparison.OrdinalIgnoreCase) >= 0 ? "端口被其他程序占用，没有停止该程序。" : "操作未完成；请查看详情和本机日志。";
                    ShowIssue(message, output);
            } else {
                if (action == "stop" && (scope == "All" || scope == "Director")) {
                    var capture = FindCapture(); if (capture != null) capture.Close();
                }
                actionState.Text = action == "stop" ? "已验证关停。此操作没有结束抖音推流。" : action == "restart" ? "已完成重启，并验证接口可用。" : "本机服务已通过启动检查。";
                detail.Text = result.Item2;
            }
        } catch (Exception ex) { ShowIssue("启动管理脚本失败。", ex.Message); }
        finally { SetBusy(false); }
        await Refresh();
    }
    Tuple<int,string> InvokeLauncher(string scope, string action)
    {
        var ps = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
        var file = Path.Combine(Desktop.Root,"scripts","Start-LiveSuite.ps1");
        var args = "-NoProfile -NonInteractive -File \"" + file + "\" -NoWindows -Scope " + scope;
        args += qa ? " -Qa" : "";
        args += action == "restart" ? " -Restart" : action == "stop" ? " -Stop" : "";
        using (var proc = Process.Start(new ProcessStartInfo(ps,args) { UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = Desktop.Root })) {
            var a = proc.StandardOutput.ReadToEndAsync(); var b = proc.StandardError.ReadToEndAsync();
            proc.WaitForExit(); System.Threading.Tasks.Task.WaitAll(a,b);
            var text = (a.Result + "\n" + b.Result).Trim();
            return Tuple.Create(proc.ExitCode, text.Length > 6500 ? text.Substring(text.Length - 6500) : text);
        }
    }
}
