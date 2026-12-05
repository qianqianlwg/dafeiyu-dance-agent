# Agent Dance · 本机舞蹈调度

## 启动

目前工作副本已导入本机素材。全新副本先用 Python 3.12 或更高版本创建舞蹈环境，用下列命令导入素材。舞蹈不改原数据分析项目的 Python 版本约束，也不依赖其旧 `.venv`。

```powershell
py -3.12 -m venv .venv-dance
.\.venv-dance\Scripts\python.exe -m pip install -r dance-requirements.txt
.\.venv-dance\Scripts\python.exe -B scripts/import_dance.py "C:\Users\Administrator\Desktop\ai舞蹈" --cards "D:\可选路径\Terra_新版动作卡_281版本.csv"
.\run-dance.cmd
```

导入只读旧项目；`--cards` 省略时不用文字动作卡，只使用编号、动作速度评分和真实时长。动作素材和卡片须编号、动作 ID、版本及秒数一致，才采用文字说明。重新导入不会覆盖目标库已有的审核决定；正常编舞只读 `D:\agentdance` 的库，不跟旧调度台双向同步。素材、原曲、角色、FFmpeg、调度结果留在本机 `assets/`，不提交 Git，也不要把本机使用的授权素材发布出去。

同一个服务：

| 页面 | 用途 |
| --- | --- |
| `http://127.0.0.1:18790/dance` | 原舞台、角色和布局、播放、指令模式、调度记录与请求耗时、用量 |
| `http://127.0.0.1:18790/dance/compose` | 选本机原曲，自动选段或指定区间，选择一种动作卡 |
| `http://127.0.0.1:18790/dance/motions` | 分类、搜索、预览、审核开启、停用、撤回审核 |

主站 `ws_app:app` 也挂载同一路由。舞蹈调度只允许本机回环访问，写操作还要求同源与本机会话令牌。不要将任何现有后台通过公网代理转发。独立舞台 `run-dance.cmd` 绑定回环并关闭代理头处理；原服务与旧目录不用启动。

## 默认模型与请求

在 `D:\agentdance\.env` 本地配置 `ORCA_GEMINI_API_KEY`，再重启。默认 ORCA `gemini-4-carbon` / `LOW`；网关可通过 `ORCA_GEMINI_BASE_URL` 覆盖。没有密钥也可以预览、审核和打开原有回放，不能发起付费调度。ORCA 实扣和倍率没有配置，页面不把历史其他供应商倍率套到 ORCA。

自动调度发送完整原曲（单声道 Ogg/Opus，16 kHz，按时长分配码率，压缩文件不超过 100 KB，再用 Base64 发送）与冻结的已审全身动作文字卡（不发送视频、图片或骨架附件），让模型在**同一个响应**中选出 30–60 秒区间并返回舞句。自动选段先按听得清的歌词定位乐句并用编曲确认铺垫、蓄力、峰值和回落，再选一个完整乐句起止的区间；不硬凑、不猜词，不新增分段输出字段。指定区间模式发送该片段，同样不超过 100 KB。原曲不会被裁短或变速以满足上传大小，播放仍从原曲单独编码 AAC。调度台最多同时处理三首，各自保存回执和结果。舞谱通过原生 Gemini `submit_dance_score` 函数的 JSON 参数提交，工具以 LangChain `StructuredTool` 定义参数并执行 `invoke`；首版通过时仍只有一次请求。模型返回的 `move` 必须原样复制动作目录编号（如 `"010"`）；本地将数字和等价数字字符串归一，再核对冻结的过审目录；逐次回执保留原样。忽略多余字段，由选段起止计算片长；缺失的展示文字不拦回放，缺失或不可用的速度评分按 5 计算 blend，末句及重音仅对齐一帧以内的边界偏差。JSON 保留专业中文动作名、`sound`、`idea`、整数 `speed`，不要求模型写 `blend`、独立听感表、片号或反馈。原速优先；必要时沿用本地 0.90–1.10 倍上限，超出则保留原回答，把问题作为同一工具的 `functionResponse` 回给原模型；本地不擅自改招。切点交接受重音保护；音乐完结后追加一秒静音站姿。产物为舞台回放数据和音频，不自动导出成片，也不自动审片。

历史只迁入《恋爱ing》和《小半》，两条各保存一轮原选段和一轮编舞回执，播放文件按字节复制。新旧记录的回执不可混为一谈。首选 Carbon / LOW；仅在首轮尚未发出请求且建联失败时，用同一份输入依次切到 Neon / LOW 和 Gemini 3.8 Flash / MEDIUM。若工具参数或舞谱校验失败，回传具体错误给同一个模型；若未收到可续接的工具调用，则用原输入和纠正说明请同一个模型重新提交。两种情况最多修一次，不因此切模型；`heard:false` 直接报告，避免让模型猜音频。续轮携带原音频、前一轮函数调用及其原始签名、错误工具结果；不会复用其他任务的选段。完整工具回包不要求网关报告指定模型名或 STOP，两项元数据记录在回执中、异常提示但不作为播放门槛；明确的截断或拦截仍拒绝。网关把工具名和无名参数拆开发送时先拼成同一次调用（若两段都有调用 ID，必须相同），再按顺序只处理第一条可解析舞谱调用；其他只保留在日志；若选中的舞谱有内容问题，仍按原规则由同一模型修一次。成功即停止，逐次回执及提交的舞谱保存在 `assets/runs/<id>/receipts/`。每次发完请求体后最多等 100 秒收到舞谱函数调用（沿用首字计时字段）；收到响应头、SSE 数据、心跳、用量或思考内容都不解除该时限。不再单设开流超时。到时断开本地连接，记 `first_visible_timeout`；不切模型，也不自动重发，上游仍可能已处理或计费。其他结果未知（如网关提前返回 504）、凭据错误或后续本地渲染失败不自动重发。

编舞提示词统一编辑 `agent_configs/dance.yaml` 的 `prompt`：共享规则、动作卡格式、两种选段说明、输出示例和函数参数 Schema 字段说明。过审动作和曲目数据仍在调度时填入；字段类型、必填项和校验逻辑仍由 Python 管理。编辑后重启本机服务生效。

发给模型的动作卡采用 `编号,速度,时长`（如 `002,1/10,2.0s`），下一行放详情。默认用中文卡片详情（`prompt.catalog.description_language: zh`）。设为 `en` 可切回英文；两种卡片的英文详情由本机 `assets/motions/card-details-en.json` 提供；只对中文源文本指纹匹配的条目启用，缺少译文时沿用原卡。编舞中不调用翻译，不改原始动作卡和审核界面。`prompt.catalog.compact_v1` 控制中文简卡的详情精简：去除结构化简卡标题和重复提示，保留主动作、起收姿态和独立节奏提示；设为 `false` 可恢复原版。编舞版不做详情精简。发送前统一把类别外框去掉、详情竖线换成句号，中文标点换成半角；舞谱 JSON 的字段及类型不变。

固定编舞规则、动作卡放在请求开头，再放本次选段说明和压缩音频。只复用稳定前缀来争取隐式缓存，不调用显式缓存接口；审核动作或切换卡版本会改变对应前缀。回执记录前缀指纹和网关报告的缓存读 token，不能以此前缀指纹代替实际命中。


模型原始输入输出另外保存在 `assets/runs/<调度ID>/model-io/attempt-01.jsonl`（修正或兜底另写 `attempt-02.jsonl` 等）。`request` 保存实际请求 JSON，包括文本、工具协议、修正历史和原始 Base64 附件；`response_headers` 仅记录响应状态和内容类型；`sse_line` 逐行记录实际读到的 SSE，保留顺序、重复行和解析出错前已读到的内容；`attempt_finished` 保存本轮结果及本地校验错误。回执 `ioLog` 指向该文件。HTTP 响应未被读取的内容不在日志里，不能补录历史回包。文件仅保存在本地，不由回放 API 提供、不进 Git；包含曲目和提示词，不要随意分享。不写鉴权请求头，配置的 API Key 在输入输出中被遮蔽；日志写入失败只在回执告警，不触发模型重试。

## Python 调用

```python
from src.agents.factory import AgentFactory
from src.config.loader import ConfigLoader

agent = AgentFactory(ConfigLoader()).create("dance")
tracks = agent.dance.tracks()
job = agent.compose(tracks[0]["id"], card="v1")
print(agent.get_status(job.id))  # 轮询至 ready / failed / unknown / interrupted
# 指定区间：agent.compose(track_id, start=30, seconds=45, card="choreo")
# 本地重解算：agent.render_saved(job.id, corrected_answer)；不再发送请求
```

## 当前边界

- 待审、停用、历史下架、研究限定、非全身不送给模型。提交时冻结，审核页改动影响下一次提交，不污染正在进行的任务。
- 没有命中文字动作卡的已审动作仍允许使用，只用编号、实测快慢评分和时长，不补写未经确认的动作描述。
- 本次不迁移旧作助手、复编、下载器、历史 MP4、实验页，以及自动审片。真实需要视频评价时，仍按原视频审片约定，由 Gemini 4 Argon 独立审成片。

测试：`.\.venv-dance\Scripts\python.exe -B -m unittest discover -s tests -p "test_dance*.py" -v`。模型测试替身不发外网；本机联动测试需要先导入素材。
