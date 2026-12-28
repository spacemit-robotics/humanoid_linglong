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
humanoid_linglong。三个仓库必须安装到同一 `PREFIX`。
构建灵龙或 common 本身不会自动安装语音依赖。

运行用户需准备以下文件，密钥和证书不入库：

- `~/.config/omni_agent/llm.json`：`api_base`、`api_key`、`model_name`，可选 `extra_body`。
- `~/.config/linglong_voice/tls/fullchain.pem` 和 `key.pem`：匹配
  `<主机名>.spacemit-interaction.cc` 且受手机信任的证书。
- 机器人内网 DNS 将该域名解析到 K3；手机先连接机器人 Wi-Fi。
- 系统需提供 `espeak-ng`，生成二维码还需 `qrencode`。

HMI 和语音以同一普通用户运行，读取
`~/.local/state/humanoid-operator/linglong/connection.json`。
先确认运控服务状态和周围环境安全；语音服务不会替代 full/static 服务的准备流程。
静态模式自动准备可能使双臂运动，启动前必须固定底座并清空运动范围。

## 启停

在 SDK 根目录执行：

```bash
source build/envsetup.sh
run_linglong_voice.sh start
run_linglong_voice.sh status
run_linglong_voice.sh qr
```

语音从系统默认输出播放，K3 上通常是 `SPV Composite`。音量和输出设备在系统或全身模式的网页中设置。
`start --silent` 不播放声音，但仍会连接对话模型和执行动作，不能当作无硬件测试模式。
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
更换脚本安装路径后需重新执行一次 `autostart-on`。
普通 `stop` 不关闭下次开机自启，`autostart-off` 才关闭。

## 配置与记录

修改 `config/linglong_voice.json.in` 可调整人设、动作清单和默认天气城市；修改后重新 `mm`，
再重启语音服务。允许动作仍须存在于 HMI 当前策略/固定底座动作目录，MCP 不负责切换 FSM 或策略。
有其他客户端持有控制权时不抢占；取消动作走公共取消接口，不直接失能。

安装后的模板位于 `share/humanoid_linglong/`；启动时生成
`output/linglong_voice/run/mcp.json`，二维码在同目录 `console_qr.png`。
固定二维码只含可换取当前模式公开令牌的别名，手动控制仍需网页管理员验证。

语音日志在 `output/linglong_voice/logs/voice.log` 和 `chat.log`，重启后追加。
每次启动时检查大小，分别超过 5 MiB、20 MiB 时轮换为 `.1`。
控制、driver 和 CSV 日志的位置由机型 YAML 的 `logging.directory` 指定。
使用独立 `STAGING_PREFIX` / `PREFIX` 时，语音运行目录随该 prefix 放在其上一级目录，
避免与主 SDK 输出混用。

## 固定二维码

`run_linglong_voice.sh qr` 生成的 HTTPS 二维码在固定底座（static）和全身（full）模式下通用，切换运控服务后不需要重新生成。切换后要重新登录管理员并接管，才能操作机器人。HMI 没有运行时，扫码不能连接。HMI 自己导出的 HTTP 二维码是另一个码，与它不通用。

密钥和摘要保存在 `~/.config/linglong_voice/pairing/`（目录 0700，文件 0600）。不要把它们、二维码图片或证书私钥放进仓库。

要让旧二维码失效，按以下步骤操作：

1. 停止网页和语音服务。
2. 删除上述目录中的 `qr.key` 和 `qr.sha256`。
3. 重新运行 `run_linglong_voice.sh qr`。

已经扫码连接的手机仍持有访问令牌。要一并收回，还需停止对应的 HMI，更换各模式的公开凭据后重启。

## 只使用网页，不启动对话

不需要语音对话时，可以单独运行网页服务：

1. 复制安装目录中的 `share/humanoid_linglong/linglong-web.service.in`，把 `@WEB_SERVER@` 换成 `share/humanoid_common/operator_web/voice/ptt_server.py` 的绝对路径，`@LAN_HOST@` 换成证书域名。
2. 保存为 `~/.config/systemd/user/linglong-web.service`。
3. 执行 `systemctl --user daemon-reload` 和 `systemctl --user enable --now linglong-web.service`。

它和 `linglong-voice` 都使用 8443、8442 端口，同一时间只能运行一个。网页服务可以独立启停，不影响 HMI。

## 可选功能

以下功能默认关闭。使用语音服务时设置环境变量，只使用网页服务时在启动命令中加上对应参数：

| 功能 | 语音服务的环境变量 | 网页服务的参数和依赖 |
| --- | --- | --- |
| 固定底座：本地讲解 | `LINGLONG_BOOTH_NARRATION=1` | 不支持，只能用语音服务。`ptt_chat` 须支持 speak |
| 固定底座：录音口令 | `LINGLONG_BOOTH_ASR=/绝对路径/asr_file_demo` | 不支持，只能用语音服务。需要本机 ASR 模型和 CPU provider |
| 全身：节目播放 | `LINGLONG_FORUM_PROGRAM=/机型源码绝对路径/resources/forum/program.json` | `--forum-program <同一文件>`；python3-websocket、pw-play |
| 全身：输出设备和音量 | `LINGLONG_FULL_AUDIO=1` | `--full-audio`；pw-dump、wpctl，须以 PipeWire 会话用户运行 |
| 云端朗读 | `LINGLONG_CLOUD_TTS=1` | `--cloud-tts`；服务器环境变量 DEEPSEEK_API_KEY、pw-play |

`LINGLONG_BOOTH_ASR` 只填本机可执行文件 `asr_file_demo` 的绝对路径，不附带参数，也不填模型目录。用运行语音服务的账号执行 `test -f "$LINGLONG_BOOTH_ASR" && test -x "$LINGLONG_BOOTH_ASR"` 检查路径和执行权限。再用一段 16 kHz、单声道、16 位 PCM WAV 试跑：

```bash
"$LINGLONG_BOOTH_ASR" sample.wav --provider cpu
```

确认标准输出有一行 `文本: 介绍 K3`（内容随录音变化）。服务按同样的方式调用程序，未设置此变量时不启用录音口令。

启用云端朗读后：

- 固定底座模式的步骤讲解词，以及全身模式中管理员提交的朗读文字，会发送给 DeepSeek TTS 服务，可能按账户计费。录音不会上传。
- 云端朗读优先于本地讲解。失败时不会自动重试或改用其他服务，可在网页点「仅重试讲解」重读当前步骤，不会重复动作。
- 合成限时 60 秒，播放限时 180 秒。
- 云端密钥写在服务自己的环境文件中，不要写入命令行或机型文件。

`humanoid_common` 和本仓库都安装后，可在本仓库执行以下测试，检查固定二维码、模式切换和节目播放连接。需要 openssl、qrencode、Python 的 yaml 和 websocket-client，不启动 driver/control。

```bash
LINGLONG_PAIR_TEST_PREFIX="$PREFIX" python3 tests/test_console_switch.py
```
