"""数据分析 Agent WebSocket 调试面板。

运行: uvicorn ws_app:app --host 0.0.0.0 --port 8502 --reload
"""

import asyncio
import json
import queue
import threading
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.config.loader import ConfigLoader
from src.agents.factory import AgentFactory
import src.tools  # noqa: F401

app = FastAPI(title="Agent WebSocket Panel")

# 模块级单例——启动时就初始化
_loader: ConfigLoader | None = None
_factory: AgentFactory | None = None
_agent_cache: dict = {}
_agent_lock = threading.Lock()

# 启动时立即初始化 loader
import sys
sys.__stderr__.write("[INIT] 开始初始化 ConfigLoader...\n")
sys.__stderr__.flush()
_loader = ConfigLoader()
_loader.load_all()
_factory = AgentFactory(_loader)
sys.__stderr__.write("[INIT] ConfigLoader 初始化完成\n")
sys.__stderr__.flush()


def _ensure_loader():
    global _loader, _factory
    if _loader is None:
        with _agent_lock:
            if _loader is None:
                import sys
                sys.__stderr__.write("[ENSURE] 重新初始化 loader...\n")
                sys.__stderr__.flush()
                _loader = ConfigLoader()
                _loader.load_all()
                _factory = AgentFactory(_loader)


def _get_agent(agent_name: str):
    import sys
    if agent_name not in _agent_cache:
        with _agent_lock:
            if agent_name not in _agent_cache:
                sys.__stderr__.write(f"[AGENT] 开始创建 agent: {agent_name}\n")
                sys.__stderr__.flush()
                _ensure_loader()
                sys.__stderr__.write(f"[AGENT] loader 已加载\n")
                sys.__stderr__.flush()
                _agent_cache[agent_name] = _factory.create(agent_name)
                sys.__stderr__.write(f"[AGENT] agent 创建完成: {agent_name}\n")
                sys.__stderr__.flush()
    return _agent_cache[agent_name]


# HTML 前端页面
HTML_CONTENT = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Agent 调试面板</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f8f9fa;
            color: #212529;
            height: 100vh;
            display: flex;
        }
        .sidebar {
            width: 260px;
            background: #fff;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 10px;
            border-right: 1px solid #dee2e6;
            box-shadow: 1px 0 4px rgba(0,0,0,0.04);
        }
        .sidebar h2 { color: #4361ee; font-size: 17px; margin-bottom: 6px; }
        .sidebar button {
            padding: 9px 14px;
            background: #fff;
            border: 1px solid #dee2e6;
            color: #495057;
            border-radius: 6px;
            cursor: pointer;
            font-size: 13px;
            transition: all 0.15s;
        }
        .sidebar button:hover { background: #e9ecef; border-color: #adb5bd; }
        .sidebar button.stop-btn { background: #e03131; border-color: #e03131; color: #fff; }
        .sidebar button.stop-btn:hover { background: #c92a2a; }
        .sidebar button:disabled { opacity: 0.45; cursor: not-allowed; }
        .quick-questions { margin-top: 16px; }
        .quick-questions h3 { color: #868e96; font-size: 12px; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.5px; }
        .quick-questions button { width: 100%; margin-bottom: 6px; text-align: left; font-size: 12px; }
        .main {
            flex: 1;
            display: flex;
            flex-direction: column;
            max-width: 900px;
            margin: 0 auto;
            width: 100%;
            padding: 20px 20px 20px 30px;
            overflow: hidden;
        }
        .chat-container {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            background: #fff;
            border-radius: 10px;
            border: 1px solid #dee2e6;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        }
        .message { margin-bottom: 20px; animation: fadeIn 0.2s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
        .message.user { display: flex; justify-content: flex-end; }
        .bubble {
            display: inline-block;
            padding: 12px 18px;
            border-radius: 14px;
            max-width: 85%;
            word-wrap: break-word;
            line-height: 1.6;
            font-size: 14px;
        }
        .message.user .bubble {
            background: #4361ee;
            color: #fff;
        }
        .message.assistant .bubble {
            background: #f1f3f5;
            color: #212529;
            border: 1px solid #e9ecef;
        }
        .bubble-text {
            line-height: 1.7;
            font-size: 14px;
            color: #212529;
            margin-top: 10px;
        }
        .bubble-text h1, .bubble-text h2, .bubble-text h3 { margin: 12px 0 6px; }
        .bubble-text p { margin: 6px 0; }
        .bubble-text table {
            border-collapse: collapse;
            width: 100%;
            margin: 10px 0;
            font-size: 13px;
        }
        .bubble-text th {
            background: #4361ee;
            color: #fff;
            padding: 8px 12px;
            text-align: left;
            font-weight: 500;
        }
        .bubble-text td {
            padding: 8px 12px;
            border-bottom: 1px solid #e9ecef;
        }
        .bubble-text tr:nth-child(even) td { background: #f8f9fa; }
        .bubble-text code {
            background: #e9ecef;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 13px;
        }
        .bubble-text pre {
            background: #f1f3f5;
            padding: 12px;
            border-radius: 6px;
            overflow-x: auto;
            font-size: 13px;
            margin: 8px 0;
        }
        .bubble-text ul, .bubble-text ol { margin: 6px 0; padding-left: 20px; }
        .bubble-text li { margin: 3px 0; }
        .bubble-text blockquote {
            border-left: 3px solid #4361ee;
            padding-left: 12px;
            color: #868e96;
            margin: 8px 0;
        }
        .reasoning-box {
            background: #fff9db;
            border: 1px solid #ffd43b;
            border-radius: 8px;
            padding: 10px 14px;
            margin-bottom: 8px;
        }
        .reasoning-header {
            color: #f08c00;
            font-size: 12px;
            cursor: pointer;
            font-weight: 600;
            user-select: none;
        }
        .reasoning-header::before {
            content: '▶ ';
            font-size: 10px;
        }
        .reasoning-box.expanded .reasoning-header::before {
            content: '▼ ';
        }
        .reasoning-content {
            color: #495057;
            font-size: 13px;
            margin-top: 8px;
            white-space: pre-wrap;
            line-height: 1.6;
            display: none;
        }
        .reasoning-box.expanded .reasoning-content {
            display: block;
        }
        .tool-box {
            background: #f1f3f5;
            border: 1px solid #dee2e6;
            border-left: 3px solid #4361ee;
            border-radius: 6px;
            padding: 10px 14px;
            margin-bottom: 8px;
        }
        .tool-box.running { border-left-color: #f08c00; }
        .tool-box.expanded { background: #fff; }
        .tool-header {
            color: #4361ee;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            user-select: none;
        }
        .tool-header::before {
            content: '▶ ';
            font-size: 10px;
        }
        .tool-box.expanded .tool-header::before {
            content: '▼ ';
        }
        .tool-box.running .tool-header { color: #f08c00; }
        .tool-body { display: none; }
        .tool-box.expanded .tool-body { display: block; }
        .tool-box.running .tool-body { display: block; }
        .tool-args {
            color: #868e96;
            font-size: 11px;
            margin-top: 4px;
            font-family: 'SF Mono', 'Fira Code', monospace;
            white-space: pre-wrap;
            max-height: 80px;
            overflow-y: auto;
        }
        .tool-result {
            background: #f8f9fa;
            color: #495057;
            font-size: 12px;
            padding: 8px 10px;
            margin-top: 8px;
            border-radius: 4px;
            white-space: pre-wrap;
            overflow-x: auto;
            max-height: 240px;
            border: 1px solid #e9ecef;
            font-family: 'SF Mono', 'Fira Code', monospace;
            line-height: 1.5;
        }
        .input-area {
            margin-top: 14px;
            display: flex;
            gap: 10px;
        }
        #input {
            flex: 1;
            padding: 12px 18px;
            background: #fff;
            border: 1px solid #dee2e6;
            color: #212529;
            border-radius: 10px;
            font-size: 14px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
            transition: border-color 0.15s;
        }
        #input:focus { outline: none; border-color: #4361ee; box-shadow: 0 0 0 3px rgba(67,97,238,0.15); }
        #send-btn {
            padding: 12px 28px;
            background: #4361ee;
            border: none;
            color: #fff;
            border-radius: 10px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            transition: all 0.15s;
        }
        #send-btn:hover { background: #3b5bdb; }
        #send-btn:disabled { background: #adb5bd; cursor: not-allowed; }
        .status { color: #868e96; font-size: 11px; margin-top: 8px; }
        .status.connected { color: #2b8a3e; }
        .hidden { display: none; }
        .cursor::after {
            content: '▮';
            animation: blink 1s infinite;
            color: #4361ee;
        }
        @keyframes blink { 0%, 50% { opacity: 1; } 51%, 100% { opacity: 0; } }
    </style>
</head>
<body>
    <div class="sidebar">
        <h2>Agent 调试面板</h2>
        <button id="reload-btn">重新加载 Agent</button>
        <button id="clear-btn">清空对话</button>
        <button id="stop-btn" class="stop-btn hidden">停止生成</button>
        <div class="status" id="status">已连接</div>

        <div class="quick-questions">
            <h3>快捷问题</h3>
            <button onclick="sendQuick('最近一个月的 dau 趋势')">最近一个月的 dau 趋势</button>
            <button onclick="sendQuick('现有的vip策略是什么')">现有的vip策略是什么</button>
            <button onclick="sendQuick('最近哪些团队最活跃')">最近哪些团队最活跃</button>
        </div>
    </div>

    <div class="main">
        <div class="chat-container" id="chat"></div>
        <div class="input-area">
            <input type="text" id="input" placeholder="输入你的问题…">
            <button id="send-btn">发送</button>
        </div>
    </div>

    <script>
        // 简易 Markdown → HTML 渲染器（无需外部依赖）
        function simpleMarkdown(text) {
            if (!text) return '';
            let html = text;

            // 转义 HTML
            html = html.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

            // 代码块 ```...```
            html = html.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');

            // 行内代码 `...`
            html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

            // 表格
            html = html.replace(/(?:^|\n)(\|[^\n]+\|\n\|[-\s:|]+\|\n((?:\|[^\n]+\|\n?)*))/gm, function(match) {
                let rows = match.trim().split('\n').filter(r => r.includes('|'));
                rows = rows.filter(r => !/^[\|\-\s:]+$/.test(r.replace(/\|/g, '').trim()));
                if (rows.length === 0) return match;
                let html = '<table>';
                rows.forEach((row, i) => {
                    let cells = row.split('|').filter(c => c.trim() !== '').map(c => c.trim().replace(/^&amp;/, ''));
                    let tag = i === 0 ? 'th' : 'td';
                    if (i === 0 && rows.length > 1 && /^[\|\-\s:]+$/.test(rows[0])) {
                        // skip separator row
                    } else {
                        html += '<tr>' + cells.map(c => '<' + tag + '>' + c + '</' + tag + '>').join('') + '</tr>';
                    }
                });
                html += '</table>';
                return html;
            });

            // 标题 ### ...
            html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');
            html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
            html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');

            // 粗体 **...**
            html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

            // 斜体 *...*
            html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');

            // 无序列表
            html = html.replace(/(?:^|\n)(- .+)/g, '<li>$1</li>');
            html = html.replace(/<li>(.+?)<\/li>/g, function() { return '<ul>' + arguments[0] + '</ul>'; });
            html = html.replace(/<li>/g, '<li>').replace(/<\/li>\s*<li>/g, '</li><li>');

            // 引用 > ...
            html = html.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');

            // 水平线 ---
            html = html.replace(/^---$/gm, '<hr>');

            // 换行
            html = html.replace(/\n\n/g, '</p><p>');
            html = html.replace(/\n/g, '<br>');
            html = '<p>' + html + '</p>';

            // 清理空段落
            html = html.replace(/<p>\s*<\/p>/g, '');
            html = html.replace(/<p><br><\/p>/g, '');

            return html;
        }

        let ws;
        let isGenerating = false;
        let currentAssistantMsg = null;
        let currentReasoningBoxes = [];
        let currentToolBoxes = {};
        let currentTextBox = null;
        let newReasoningStep = false;

        function connect() {
            ws = new WebSocket(`ws://${location.host}/ws`);

            ws.onopen = () => {
                const s = document.getElementById('status');
                s.textContent = '已连接';
                s.className = 'status connected';
            };

            ws.onclose = () => {
                const s = document.getElementById('status');
                s.textContent = '连接断开';
                s.className = 'status';
                setTimeout(connect, 2000);
            };

            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                handleMessage(data);
            };

            ws.onerror = () => {
                document.getElementById('status').textContent = '连接错误';
            };
        }

        function renderMarkdown(el, text) {
            el.innerHTML = simpleMarkdown(text);
        }

        function handleMessage(data) {
            const type = data.type;

            if (type === 'history') {
                const chat = document.getElementById('chat');
                chat.innerHTML = '';
                for (const msg of data.messages) {
                    if (msg.role === 'user') {
                        renderUserMessage(msg.content);
                    } else {
                        renderAssistantMessage(msg, false);
                    }
                }
            }
            else if (type === 'start') {
                isGenerating = true;
                newReasoningStep = false;
                currentReasoningBoxes = [];
                currentToolBoxes = {};
                currentTextBox = null;
                updateButtons();
                currentAssistantMsg = createAssistantContainer();
            }
            else if (type === 'reasoning') {
                const content = data.content || '';
                if (content) {
                    if (newReasoningStep || currentReasoningBoxes.length === 0) {
                        const box = createReasoningBox(currentAssistantMsg);
                        currentReasoningBoxes.push(box);
                        newReasoningStep = false;
                    }
                    const lastBox = currentReasoningBoxes[currentReasoningBoxes.length - 1];
                    lastBox.content.textContent += content;
                }
            }
            else if (type === 'tool_start') {
                const id = data.id || 't_' + Date.now();
                const box = createToolBox(currentAssistantMsg, id, data.name, 'running');
                currentToolBoxes[id] = box;
            }
            else if (type === 'tool_call') {
                const id = data.id;
                if (id && !currentToolBoxes[id]) {
                    currentToolBoxes[id] = createToolBox(currentAssistantMsg, id, data.name, 'running');
                }
                if (id && currentToolBoxes[id]) {
                    const box = currentToolBoxes[id];
                    box.el.classList.add('running');
                    box.name.textContent = data.name || box.toolName;
                    box.toolName = data.name || box.toolName;
                    box.args.textContent = data.args ? JSON.stringify(data.args, null, 2) : '';
                }
            }
            else if (type === 'tool_result') {
                const id = data.id;
                if (id && currentToolBoxes[id]) {
                    const box = currentToolBoxes[id];
                    box.el.classList.remove('running');
                    box.name.textContent = box.toolName || data.name || '';
                    // 尝试格式化 JSON
                    let resultText = data.content || '';
                    if (typeof resultText === 'string') {
                        try {
                            const parsed = JSON.parse(resultText);
                            resultText = JSON.stringify(parsed, null, 2);
                        } catch(e) {
                            // 不是 JSON，保持原样
                        }
                    } else {
                        resultText = JSON.stringify(resultText, null, 2);
                    }
                    box.result.textContent = resultText;
                    box.result.classList.remove('hidden');
                    newReasoningStep = true;
                }
            }
            else if (type === 'token') {
                if (!currentTextBox) {
                    currentTextBox = document.createElement('div');
                    currentTextBox.className = 'bubble-text cursor';
                    currentTextBox._rawText = '';
                    currentAssistantMsg.appendChild(currentTextBox);
                }
                currentTextBox._rawText += data.content || '';
                renderMarkdown(currentTextBox, currentTextBox._rawText);
                scrollToBottom();
            }
            else if (type === 'done' || type === 'stopped' || type === 'error') {
                isGenerating = false;
                updateButtons();
                if (currentTextBox) {
                    currentTextBox.classList.remove('cursor');
                    if (currentTextBox._rawText) {
                        renderMarkdown(currentTextBox, currentTextBox._rawText);
                    }
                }
                if (type === 'error') {
                    if (!currentTextBox) {
                        currentTextBox = document.createElement('div');
                        currentTextBox.className = 'bubble-text';
                        currentTextBox._rawText = '';
                        currentAssistantMsg.appendChild(currentTextBox);
                    }
                    currentTextBox._rawText += '\n\n❌ 错误: ' + (data.content || '');
                    renderMarkdown(currentTextBox, currentTextBox._rawText);
                }
                saveToHistory();
                currentAssistantMsg = null;
                currentTextBox = null;
                currentReasoningBoxes = [];
                currentToolBoxes = {};
            }
        }

        function saveToHistory() {
            // history is maintained server-side via WebSocket messages
        }

        function createAssistantContainer() {
            const chat = document.getElementById('chat');
            const msg = document.createElement('div');
            msg.className = 'message assistant';
            chat.appendChild(msg);
            scrollToBottom();
            return msg;
        }

        function createReasoningBox(container) {
            const box = document.createElement('div');
            box.className = 'reasoning-box';

            const header = document.createElement('div');
            header.className = 'reasoning-header';
            header.textContent = '思考过程';
            header.onclick = () => box.classList.toggle('expanded');

            const content = document.createElement('div');
            content.className = 'reasoning-content';

            box.appendChild(header);
            box.appendChild(content);
            container.appendChild(box);
            scrollToBottom();

            box.content = content;
            return box;
        }

        function createToolBox(container, id, name, status) {
            const el = document.createElement('div');
            el.className = 'tool-box' + (status === 'running' ? ' running expanded' : '');

            const header = document.createElement('div');
            header.className = 'tool-header';
            header.textContent = name;
            header.onclick = () => el.classList.toggle('expanded');

            const body = document.createElement('div');
            body.className = 'tool-body';

            const args = document.createElement('div');
            args.className = 'tool-args';

            const result = document.createElement('div');
            result.className = 'tool-result hidden';

            body.appendChild(args);
            body.appendChild(result);
            el.appendChild(header);
            el.appendChild(body);
            container.appendChild(el);
            scrollToBottom();

            return { el, name: header, args, result, toolName: name };
        }

        function renderUserMessage(content) {
            const chat = document.getElementById('chat');
            const msg = document.createElement('div');
            msg.className = 'message user';
            const bubble = document.createElement('div');
            bubble.className = 'bubble';
            bubble.textContent = content;
            msg.appendChild(bubble);
            chat.appendChild(msg);
            scrollToBottom();
        }

        function renderAssistantMessage(data, live) {
            const container = createAssistantContainer();
            if (data.reasoning_steps && data.reasoning_steps.length > 0) {
                for (const step of data.reasoning_steps) {
                    const box = createReasoningBox(container);
                    box.content.textContent = step;
                }
            }
            if (data.tools) {
                for (const id of data.tool_order || []) {
                    const tc = data.tools[id];
                    if (tc) {
                        const box = createToolBox(container, id, tc.name, tc.status);
                        box.args.textContent = tc.args ? JSON.stringify(tc.args, null, 2) : '';
                        if (tc.result) {
                            box.result.textContent = tc.result;
                            box.result.classList.remove('hidden');
                        }
                    }
                }
            }
            if (data.content) {
                const text = document.createElement('div');
                text.className = 'bubble-text';
                renderMarkdown(text, data.content);
                container.appendChild(text);
            }
        }

        function scrollToBottom() {
            const chat = document.getElementById('chat');
            requestAnimationFrame(() => {
                chat.scrollTop = chat.scrollHeight;
            });
        }

        function updateButtons() {
            document.getElementById('stop-btn').classList.toggle('hidden', !isGenerating);
            document.getElementById('send-btn').disabled = isGenerating;
            document.getElementById('input').disabled = isGenerating;
            document.getElementById('clear-btn').disabled = isGenerating;
            document.getElementById('reload-btn').disabled = isGenerating;
        }

        function send() {
            const input = document.getElementById('input');
            const text = input.value.trim();
            if (!text || isGenerating) return;
            if (!ws || ws.readyState !== WebSocket.OPEN) {
                alert('WebSocket 未连接，请稍后再试');
                return;
            }

            renderUserMessage(text);
            ws.send(JSON.stringify({type: 'query', content: text}));
            input.value = '';
        }

        function sendQuick(text) {
            if (isGenerating) return;
            if (!ws || ws.readyState !== WebSocket.OPEN) {
                alert('WebSocket 未连接，请稍后再试');
                return;
            }
            renderUserMessage(text);
            ws.send(JSON.stringify({type: 'query', content: text}));
        }

        function stop() {
            ws.send(JSON.stringify({type: 'stop'}));
            isGenerating = false;
            updateButtons();
        }

        function clear() {
            ws.send(JSON.stringify({type: 'clear'}));
            document.getElementById('chat').innerHTML = '';
        }

        function reload() {
            ws.send(JSON.stringify({type: 'reload'}));
        }

        document.getElementById('send-btn').onclick = send;
        document.getElementById('stop-btn').onclick = stop;
        document.getElementById('clear-btn').onclick = clear;
        document.getElementById('reload-btn').onclick = reload;
        document.getElementById('input').onkeydown = (e) => {
            if (e.key === 'Enter') send();
        };

        connect();
    </script>
</body>
</html>
"""


@app.get("/")
async def get_index():
    return HTMLResponse(HTML_CONTENT)


# WebSocket 连接管理
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active.remove(ws)


manager = ConnectionManager()

# 每个 WebSocket 连接的会话状态
_sessions: dict[WebSocket, dict] = {}


def _run_agent_stream(query: str, ws: WebSocket, session: dict, loop: asyncio.AbstractEventLoop):
    """后台线程运行 Agent，通过 WebSocket 发送事件。"""
    import sys
    sys.__stderr__.write(f"[THREAD] 开始运行 Agent, query={query[:50]}\n")
    sys.__stderr__.flush()

    try:
        agent = _get_agent("data_analysis")
        sys.__stderr__.write(f"[THREAD] Agent 创建成功\n")
        sys.__stderr__.flush()

        stop_event = session.get("stop_event")
        new_reasoning_step = False

        for chunk in agent.stream_chat(query, thread_id=f"ws_{id(ws)}"):
            if stop_event and stop_event.is_set():
                asyncio.run_coroutine_threadsafe(ws.send_json({"type": "stopped"}), loop)
                return

            ctype = chunk.get("type")
            sys.__stderr__.write(f"[THREAD] chunk type={ctype}\n")
            sys.__stderr__.flush()

            # 处理 reasoning 分段逻辑
            if ctype == "reasoning":
                content = chunk.get("content", "")
                if content:
                    chunk["_new_step"] = new_reasoning_step
                    new_reasoning_step = False

            elif ctype == "tool_result":
                new_reasoning_step = True

            # 使用 run_coroutine_threadsafe 在主 event loop 中发送
            asyncio.run_coroutine_threadsafe(ws.send_json(chunk), loop)

        asyncio.run_coroutine_threadsafe(ws.send_json({"type": "done"}), loop)
        sys.__stderr__.write(f"[THREAD] Agent 完成\n")
        sys.__stderr__.flush()

    except Exception as e:
        import traceback
        sys.__stderr__.write(f"[THREAD] 错误: {e}\n")
        traceback.print_exc(file=sys.__stderr__)
        asyncio.run_coroutine_threadsafe(ws.send_json({"type": "error", "content": str(e)}), loop)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    import sys
    sys.__stderr__.write("[WS] WebSocket 连接建立\n")
    sys.__stderr__.flush()

    await manager.connect(ws)
    session = {
        "messages": [],
        "stop_event": threading.Event(),
        "thread": None,
    }
    _sessions[ws] = session

    try:
        # 发送历史消息
        await ws.send_json({"type": "history", "messages": session["messages"]})

        while True:
            data = await ws.receive_json()
            ctype = data.get("type")
            sys.__stderr__.write(f"[WS] 收到消息 type={ctype}\n")
            sys.__stderr__.flush()

            if ctype == "query":
                content = data.get("content", "")
                session["messages"].append({
                    "role": "user",
                    "content": content,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                })
                session["stop_event"].clear()

                await ws.send_json({"type": "start"})

                # 获取当前 asyncio event loop，传给后台线程
                loop = asyncio.get_running_loop()

                # 启动后台线程运行 Agent
                t = threading.Thread(
                    target=_run_agent_stream,
                    args=(content, ws, session, loop),
                    daemon=True,
                )
                session["thread"] = t
                t.start()

            elif ctype == "stop":
                session["stop_event"].set()

            elif ctype == "clear":
                session["messages"] = []

            elif ctype == "reload":
                with _agent_lock:
                    _agent_cache.pop("data_analysis", None)

    except WebSocketDisconnect:
        manager.disconnect(ws)
        _sessions.pop(ws, None)
        if session.get("thread"):
            session["stop_event"].set()


# Dance pages share the host app, but their routes enforce loopback access.
from src.dance.web import router as dance_router
app.include_router(dance_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8502)
