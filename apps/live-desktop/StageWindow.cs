using System;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

internal sealed class StageWindow : Window
{
    readonly WebView2 view = new WebView2();
    readonly TextBlock status = new TextBlock();
    readonly Uri target;
    readonly string profile;
    readonly bool smoke;
    internal bool IsEditor { get; private set; }
    bool started, released, closing;
    internal WebView2 View { get { return view; } }
    internal event EventHandler Ready;
    internal StageWindow(string origin, string data, bool editor, bool testAudio = false)
    {
        smoke = testAudio; IsEditor = editor;
        target = new Uri(origin + (editor ? "/audience?preview=1&edit=1" : "/audience"));
        profile = Path.Combine(data, editor ? "editor-profile" : "capture-profile");
        Title = editor ? "大肥鱼 · 观众画面编辑（静音）" : "大肥鱼 · 观众画面";
        WindowStartupLocation = WindowStartupLocation.CenterScreen;
        Background = new SolidColorBrush(Color.FromRgb(17, 26, 39));
        Height = Math.Min(editor ? 880 : 960, SystemParameters.WorkArea.Height - 24);
        Width = editor ? Math.Min(1060, SystemParameters.WorkArea.Width - 24) : (Height - 40) * 9 / 16 + 15;
        MinHeight = editor ? 420 : 320;
        MinWidth = editor ? 550 : 200;
        ResizeMode = editor ? ResizeMode.CanResize : ResizeMode.CanMinimize;
        var root = new Grid();
        root.Children.Add(view); view.Visibility = Visibility.Hidden;
        status.Text = "正在连接本机舞台…"; status.Foreground = Brushes.White;
        status.FontSize = 17; status.Margin = new Thickness(24); status.TextWrapping = TextWrapping.Wrap;
        status.VerticalAlignment = VerticalAlignment.Center; status.HorizontalAlignment = HorizontalAlignment.Center;
        root.Children.Add(status); Content = root;
        Loaded += async delegate { await LoadStage(); };
        Closing += async (sender, args) => {
            if (released || view.CoreWebView2 == null) return;
            args.Cancel = true;
            if (closing) return;
            closing = true;
            // Navigate away to let the existing output page send its detach event.
            // If the process or page has vanished, the director's lease also expires.
            var left = new TaskCompletionSource<bool>();
            view.CoreWebView2.NavigationCompleted += (s, e) => left.TrySetResult(e.IsSuccess);
            try { view.CoreWebView2.Navigate("about:blank"); await Task.WhenAny(left.Task, Task.Delay(1200)); }
            catch (InvalidOperationException) { }
            released = true; Close();
        };
        Closed += delegate { released = true; view.Dispose(); };
    }
    async Task LoadStage()
    {
        if (started) return; started = true;
        try {
            var options = smoke ? new CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required --mute-audio") : null;
            var env = await CoreWebView2Environment.CreateAsync(null, profile, options);
            if (released) return;
            await view.EnsureCoreWebView2Async(env);
            if (released) return;
            var core = view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.Settings.IsWebMessageEnabled = false;
            core.Settings.AreHostObjectsAllowed = false;
            core.NewWindowRequested += (s, e) => { e.Handled = true; };
            core.PermissionRequested += (s, e) => { e.State = CoreWebView2PermissionState.Deny; };
            core.NavigationStarting += (s, e) => {
                if (e.Uri != target.AbsoluteUri && !(closing && e.Uri == "about:blank")) e.Cancel = true;
            };
            core.ProcessFailed += (s, e) => ShowError("观众画面渲染已断开。请关闭这个窗口后重新打开。");
            core.NavigationCompleted += (s, e) => {
                if (closing) return;
                if (!e.IsSuccess || e.HttpStatusCode >= 400) {
                    ShowError("没有连接到观众舞台。请先启动直播后台，再重新打开这个窗口。"); return;
                }
                status.Visibility = Visibility.Collapsed; view.Visibility = Visibility.Visible;
                if (Ready != null) Ready(this, EventArgs.Empty);
            };
            core.Navigate(target.AbsoluteUri);
        } catch (Exception ex) {
            if (!released) ShowError("采集窗口无法启动。请检查 Microsoft Edge WebView2 Runtime。\n" + ex.GetType().Name);
        }
    }
    void ShowError(string message)
    {
        status.Text = message; status.Visibility = Visibility.Visible; view.Visibility = Visibility.Hidden;
    }
}
