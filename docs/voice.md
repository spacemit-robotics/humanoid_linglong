# 灵龙网页语音部署

手机扫码进入 HTTPS 页面，按住说话；K3 本地运行 ASR 和 TTS，对话模型按本机
`llm.json` 调用云端 API。动作通过 common 的 MCP 客户端进入 HMI，和 TUI、网页、App
共用控制权与动作接口，不直接操作电机或共享内存。

| 所属仓库 | 内容 |
| --- | --- |
| humanoid_linglong | 人设、动作白名单、声卡、启动脚本和用户服务 |
| humanoid_common | Web 语音面板、HTTPS 适配、MCP 操作客户端 |
| omni_agent | `ptt_chat` 语音引擎、时间和天气工具 |
| llm | 通用模型请求及流式响应 |

## 准备

按 omni_agent 的说明构建语音依赖并准备模型，再分别编译 omni_agent、humanoid_common、
humanoid_linglong。三个仓库必须安装到同一 `PREFIX`；不再单独构建 humanoid_operator_mcp 仓库。
构建灵龙或 common 本身不会自动安装语音依赖。

运行用户需准备以下文件，密钥和证书不入库：

- `~/.config/omni_agent/llm.json`：`api_base`、`api_key`、`model_name`，可选 `extra_body`。
- `~/.config/linglong_voice/tls/fullchain.pem` 和 `key.pem`：匹配
  `<主机名>.spacemit-interaction.cc` 且受手机信任的证书。
- 机器人内网 DNS 将该域名解析到 K3；手机先连接机器人 Wi-Fi。
- 系统需提供 `espeak-ng`，生成二维码还需 `qrencode`。

HMI 和语音以同一普通用户运行，读取
`~/.local/state/humanoid-operator/linglong/connection.json`。
先确认运控服务状态与展示环境安全；语音服务不会替代 full/static 服务的准备流程。
静态模式自动准备可能使双臂运动，启动前必须固定底座并清空运动范围。

## 启停

在 SDK 根目录执行：

```bash
source build/envsetup.sh
run_linglong_voice.sh start
run_linglong_voice.sh status
run_linglong_voice.sh qr
```

语音播放使用系统默认输出；K3 默认输出通常是 `SPV Composite`。启动时不再固定打开某张 ALSA 声卡，也不覆盖系统保存的输出音量。FULL 网页的输出选择和音量控制因此作用于语音使用的默认输出流。`--silent` 仍显式关闭语音播放。
`start --silent` 不播放声音，但仍会连接对话模型和动作工具，不是无硬件测试模式。
默认 HTTPS 端口 8443、HTTP 跳转端口 8442；YAML 的 `operator_service.voice_chat_port`
须与跳转端口一致。`start --port N` 使用 N 和 N-1，仅适合手动调试。

```bash
run_linglong_voice.sh logs
run_linglong_voice.sh stop
run_linglong_voice.sh autostart-on
systemctl --user status linglong-voice.service --no-pager
run_linglong_voice.sh autostart-off
```

`autostart-on` 安装并立即启动用户服务，启用 linger 后无需登录即可开机启动。
它与 `linglong@full.service` / `linglong@static.service` 分开管理；语音启动失败后每 15 秒重试。
更换脚本安装路径后需重新执行一次 `autostart-on`，旧服务不会自动改用新脚本。
普通 `stop` 不关闭下次开机自启，`autostart-off` 才关闭。

## 配置与记录

修改 `config/linglong_voice.json.in` 可调整人设、动作清单和默认天气城市；修改后重新 `mm`，
再重启语音服务。允许动作仍须存在于 HMI 当前策略/固定底座动作目录，MCP 不负责切换 FSM 或策略。
有其他客户端持有控制权时不抢占；取消动作走公共取消接口，不直接失能。

安装后的模板位于 `share/humanoid_linglong/`；启动时生成
`output/linglong_voice/run/mcp.json`，二维码在同目录 `console_qr.png`。
固定二维码只含可换取当前模式公开令牌的别名，手动控制仍需网页管理员验证。

语音日志在 `output/linglong_voice/logs/voice.log` 和 `chat.log`，重启后追加；
启动时分别超过 5 MiB / 20 MiB 才轮换一份 `.1`，不是运行中的硬容量上限。
控制、driver 和 CSV 日志仍由机型 YAML 的 `logging.directory` 管理。
使用独立 `STAGING_PREFIX` / `PREFIX` 时，语音运行目录随该 prefix 放在其上一级目录，
避免与主 SDK 输出混用。

## 一个展台二维码切换 FULL / STATIC

先在同一安装目录运行 `run_linglong_voice.sh qr`，把生成的 PNG 打印贴在展台。固定 HTTPS 入口使用独立的配对密钥；FULL、STATIC 的 HMI 各自管理本模式的凭据，共用活动连接文件。切换运控服务后可使用原二维码；重新登录管理员、接管后才能操作。没有活动 HMI 时不会发放令牌。HMI 自己导出的 HTTP 二维码与这个固定 HTTPS 码不同。

密钥与摘要在 `~/.config/linglong_voice/pairing/`（目录 0700，文件 0600）。不要把它们、PNG 或证书私钥放进仓库。需作废展台码时停用转播和语音服务、删除该目录内的 qr.key 和 qr.sha256、重新运行 qr、更换现场贴纸。要撤回已换出的公开令牌，还须停对应 HMI，轮换各模式的公开 credential 后重启。

仅用网页或论坛音轨时，可用安装目录 `share/humanoid_linglong/linglong-web.service.in`：把 `@WEB_SERVER@` 换成 common 安装的 `share/humanoid_common/operator_web/voice/ptt_server.py` 绝对路径，`@LAN_HOST@` 换成证书域名，保存到 `~/.config/systemd/user/linglong-web.service`。执行 `systemctl --user daemon-reload` 和 `systemctl --user enable --now linglong-web.service`。它与 linglong-voice 共用 8443/8442，同一时间只运行一个。无引擎模式不启动对话；HTTPS/WSS 页面独立于引擎和 HMI 的启停。

| 用途 | 语音启动脚本的环境变量 | 无引擎服务的附加参数 / 依赖 |
|---|---|---|
| STATIC 本地讲解 | `LINGLONG_BOOTH_NARRATION=1` | 仅语音服务；须确认安装的 ptt_chat 支持 speak |
| STATIC 按住录音、只转写 | `LINGLONG_BOOTH_ASR=/绝对路径/asr_file_demo` | 仅语音服务；需要本机 ASR 模型和 CPU provider |
| FULL 论坛音轨 | `LINGLONG_FORUM_PROGRAM=/机型源码绝对路径/resources/forum/program.json` | `--forum-program <同一文件>`；python3-websocket、pw-play |
| FULL 默认输出、系统音量 | `LINGLONG_FULL_AUDIO=1` | `--full-audio`；pw-dump、wpctl，须以 PipeWire 会话用户运行 |
| 云端朗读 | `LINGLONG_CLOUD_TTS=1` | `--cloud-tts`；服务器环境变量 DEEPSEEK_API_KEY、pw-play |

`LINGLONG_BOOTH_ASR` 只填本机可执行文件 `asr_file_demo` 的绝对路径，不附带参数，也不填模型目录。用运行语音服务的账号执行 `test -f "$LINGLONG_BOOTH_ASR" && test -x "$LINGLONG_BOOTH_ASR"` 检查路径和执行权限。再用一段 16 kHz、单声道、16 位 PCM WAV 试跑：

```bash
"$LINGLONG_BOOTH_ASR" sample.wav --provider cpu
```

确认标准输出有一行 `文本: 介绍 K3`（内容随录音变化）。服务按同样的方式调用程序，未设置此变量时不启用录音口令。

以上功能默认不启用；选择云端后，STATIC 已确认步骤的讲解词、FULL 管理员手动提交的朗读文字会发送给 K3 所用的 DeepSeek TTS 服务，可能按账户计费。云端优先于本地讲解；不上传原始展台录音，不因失败自动重试或改发其他供应商。合成限时 60 秒、播放限时 180 秒。网页的「仅重试讲解」重读当前已确认的步骤，不重推动作。音量范围 0–100%；语音引擎使用系统默认输出，不再固定到 `SPV Composite`，由 PipeWire/WirePlumber 管理默认流路由。用服务自己的环境文件提供云密钥，勿写入命令行或机型文件。

两仓安装后在 LingLong 仓库执行 `LINGLONG_PAIR_TEST_PREFIX="$PREFIX" python3 tests/test_console_switch.py` 可在本机复核固定扫码、两次模式切换、旧令牌拒绝及论坛观察者连接。需要 openssl、qrencode、Python 的 yaml 和 websocket-client，不启动 driver/control。
