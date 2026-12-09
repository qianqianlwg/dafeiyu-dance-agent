# 本机肥鱼口播

直播导演默认预热本机肥鱼 Cute。只装 TTS，不需要 AstrBot、唱歌模型或 RVC。Windows 启动入口仍是直播套件；**不要再单独运行旧试验版 `runtime/feiyu-tts/start.ps1`**，否则会多占一份显存。

私有运行目录默认 `runtime/feiyu-tts`，也可通过进程环境 `LIVE_FEIYU_HOME` 指定同构目录；CUDA Python 包来自其同级 `music-gpu/Lib/site-packages`。当前机器已部署以下目录；迁移时请从发布源重新获取、校验许可和哈希，再准备相同布局（不提交模型、引用音频或虚拟环境）：

- `.venv/Scripts/python.exe`：隔离的 Windows Python 3.12 环境。现机使用 `runtime/music-gpu` 的 `torch/torchaudio 2.7.1+cu126`；其余依赖见同目录的 `feiyu-requirements.txt`。不在直播导演的 Python 环境安装 CUDA 包。
- `cosy-runtime/`：FunAudioLLM/CosyVoice commit `074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc`，需初始化 `third_party/Matcha-TTS` 子模块。
- `package/`：Esmerubphire/FeiyuVoice-CosyVoice3 revision `f37e9d1dda26e8b45b4e9f1b4c347c0a07b797e2`，从 Hugging Face 获取；保留目录结构，按 `files_sha256.json` 核对发布文件。仅加载 Cute F6 和 N01，未使用的 Gentle `llm.pt` 不必下载。
- `wetext-fst/{zh,en}/tn/`：ModelScope `pengzhendong/wetext` 相应路径下的 `tagger.fst` 和 `verbalizer.fst`，运行时只从本地加载。

子进程在随机回环端口仅接受带本次会话令牌的合成请求。导演数据目录下的 `feiyu.log` 可检查 `Feiyu ready` 和合成耗时；不记录口播正文或令牌。未就绪先回退 Piper；模型异常退出后，下次合成请求可按重启退避拉起服务。欢迎语一旦过期不补播；舞蹈仍在播放时口播等待原有的节目边界。正式使用角色定制权重和参考素材前请确认发布者的使用许可；训练授权不等于公开直播使用授权。
