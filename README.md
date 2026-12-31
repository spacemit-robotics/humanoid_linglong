# humanoid_linglong — 灵龙

## 项目简介

灵龙 L1 V1.4 人形机器人应用包，28 自由度（左腿 6 + 右腿 6 + 头部 2 + 左臂 7 + 右臂 7）。包含该机型专属的 YAML 配置、MuJoCo 仿真资源、RL 策略模型及启动脚本，通用控制逻辑见 `humanoid_common` 仓库。

## 功能特性

支持：
- FSM 完整流程（driver + control + hmi 三进程）
- MuJoCo 仿真与 `whole_body` 实机后端切换
- PC 单机仿真（SHM 或 UDP 本机通信）
- sim2sim 跨机推理（PC 仿真 + K3 板卡 RL 推理）
- K3 板卡实机控制（28 轴电机、并联脚踝和 Forsense IMU）
- 多套步行与动作跟踪策略；可选策略以 `config/linglong.yaml` 中的 `policy_names` 为准
- SONIC 与 SuperMimic 可在 RL 中直接切换，过渡 0.5 秒
- 仿真和实机都支持终端 TUI、网页、手机扫码和 Android App；仿真默认只开放本机访问

不支持：
- 在线训练或策略更新
- 驱动手部末端执行器（控制链路只包含 28 个身体关节）

## 快速开始

### 环境准备

**PC 端（x86_64）**：

```bash
# 系统依赖
sudo apt install -y libeigen3-dev libyaml-cpp-dev libboost-dev nlohmann-json3-dev libglfw3-dev cmake g++ python3-yaml

# MuJoCo 3.4.0
mkdir -p ~/.mujoco
wget https://github.com/google-deepmind/mujoco/releases/download/3.4.0/mujoco-3.4.0-linux-x86_64.tar.gz
tar -xzf mujoco-3.4.0-linux-x86_64.tar.gz -C ~/.mujoco/

# ONNX Runtime 1.21.0（仅需 x86_64 本机 RL 推理时安装）
wget https://github.com/microsoft/onnxruntime/releases/download/v1.21.0/onnxruntime-linux-x64-1.21.0.tgz
tar -xzf onnxruntime-linux-x64-1.21.0.tgz
sudo cp -r onnxruntime-linux-x64-1.21.0/include/* /usr/local/include/
sudo cp -r onnxruntime-linux-x64-1.21.0/lib/* /usr/local/lib/
sudo ldconfig
```

**K3 板卡端**：

```bash
# 系统依赖
sudo apt install -y libeigen3-dev libyaml-cpp-dev libboost-dev nlohmann-json3-dev spacemit-tcm pkg-config python3-yaml

# SpacemiT 定制版 ONNX Runtime（含 A100 核 EP 加速）
sudo apt remove libonnxruntime-dev libonnxruntime1.23 python3-onnxruntime
sudo apt install -y libonnx-dev libonnx-testdata libonnx1t64 \
  libonnxruntime-providers onnxruntime-tools python3-onnx \
  python3-spacemit-ort spacemit-onnxruntime
```

### 构建编译

本仓库只包含机型配置、资源和启动脚本，需在 spacemit_robot SDK 内构建：

```bash
source build/envsetup.sh
lunch k3-com260-kit-humanoid-linglong
m
```

### 模型下载

```bash
download_models_linglong.sh
```

### 运行示例

同一份 `config/linglong.yaml` 支持仿真与实机。一键脚本通过 `--sim` / `--real` 同时选择
driver 后端与 HMI 接入模式，不改 YAML；全身模式不自动上电。

```bash
run_linglong.sh --sim    # 启动三个核心进程和终端 TUI，网页为 http://127.0.0.1:8765/
```

脚本在当前终端看护进程；Ctrl+C 一起退出。已有核心进程时拒绝重复启动，不终止其他
进程。三个进程的标准输出和错误输出保存在 YAML 的 `logging.directory` 下的
`linglong_launch_*/driver.log`、`control.log`、`hmi.log`；默认根目录为 SDK 的
`log/humanoid/`，与 `events.log`、CSV 日志放在一起。
仅启动核心进程可加 `--no-tui`，再单独执行 `run_hmi_tui_linglong.sh`。

**FSM 完整仿真（三个核心进程，另开终端客户端）**：

```bash
run_driver_linglong.sh --sim # 终端1（PC，x86_64）
run_control_linglong.sh   # 终端2（PC 或 K3 板卡）
run_hmi_linglong.sh --sim # 终端3，操作服务和本机网页
run_hmi_tui_linglong.sh   # 可选终端客户端，不是第四个常驻进程
```

仿真需要手机接入时，终端3 改用以下命令，把 `PC_LAN_IP` 换成手机可访问的电脑地址。
一键脚本的 `--listen` 和 `--public-url` 只用于 `--real`：

```bash
run_hmi_linglong.sh --sim --listen 0.0.0.0 --public-url http://PC_LAN_IP:8765
```

**sim2sim（双终端）**：

```bash
run_driver_linglong.sh --sim # 终端1（PC）
run_sim2sim_linglong.sh   # 终端2（K3 板卡）
```

**K3 实机控制**：

在 K3 板卡上启动：

```bash
run_linglong.sh --real
```

实机默认只启动三个核心进程；需要同一终端显示 TUI 时加 `--tui`，也可另开终端执行
`run_hmi_tui_linglong.sh`。也可以分别运行 driver、control、HMI 三个脚本，HMI 加 `--real`；
不传模式时按 YAML 的 `driver.backend` 选择，默认是实机。
启动时在当前终端完成 sudo 认证，仅 driver 提权；control、HMI 和 TUI 保持普通用户运行。

每个新终端先执行 `source build/envsetup.sh`。首次实机调试前必须可靠吊装机器人并清空运动范围。
终端客户端按 `L` 申请控制权，再用右箭头按 `POWER_OFF → DAMP → HOME → ZERO → RL` 的顺序切换；
ZERO 显示已到位后才能进入 RL。反馈异常或控制超时时，应立即退回 DAMP 或 POWER_OFF。

**实机手机/App/扫码网页**：使用机器人自带路由器的固定内网地址，手机先连接机器人
Wi-Fi。下文把这个地址写作 `ROBOT_LAN_IP`，不要使用开发 PC、虚拟机或临时分配的地址。
服务默认仅本机监听；完成机器人内网配置后启动：

```bash
run_linglong.sh --real --listen 0.0.0.0 --public-url http://ROBOT_LAN_IP:8765
```

扫码首页默认语音；手动控制由页面下方管理员入口进入，登录后再申请控制权。
TUI/MCP 使用本机私有连接文件，不需要网页管理员密码。
长期使用时，把地址写入 YAML 的 `operator_service.bind_address` 和 `public_url`，之后启动不必再带参数。`public_url` 应使用固定 IP 或可解析的固定主机名。
固定二维码包含连接凭据，扫码自动配对，不用手填凭据；地址和凭据不变时跨重启仍有效。
服务会自动导出 `~/.local/state/humanoid-operator/linglong/access.svg`，可打印交给受信任
操作者，也可从网页右上角下载。二维码用于访问语音及状态，不包含管理员权限。离线导出命令：

```bash
run_hmi_linglong.sh --real --export-pairing --public-url http://ROBOT_LAN_IP:8765
```

扫码本身不会上电；静态展示的自动准备由服务启动配置决定。
语音服务为网页提供 HTTPS，HMI 的 HTTP/WS 只用于可信机器人内网，不应暴露公网。
App 工程与接口说明位于 common 的 `clients/android/` 和 `src/operator_service/`。
部署 APK 后，扫码打开的控制页同时提供“下载 Android App”；下载与控制共用 HMI 的
8765 端口，不需要额外的下载进程。安装后在 App 扫描同一张二维码即可配对。
ROS 2 速度与语音动作节点通过 `operator_client` 接入，可与终端、网页和 App 同时连接，
同一时间只有一个客户端持有控制权。

网页语音的构建、证书、启动和开机自启见 [网页语音部署](docs/voice.md)。
机型人设及动作白名单在 `config/linglong_voice.json.in`；启动入口为
`run_linglong_voice.sh`，通用 MCP 程序由 common 构建。

日常启动无需额外 export。仅测试自定义配置时可使用 `LINGLONG_CONFIG` / `OPERATOR_CONNECTION`。
连接文件与凭据默认位于当前用户的 `~/.local/state/humanoid-operator/linglong/`，
服务与客户端使用同一普通用户，不使用 root 启动 HMI。

### K3 开机自启

SDK、策略和机器人内网配置完成后，一次性安装两种服务，例如操作用户为 `bianbu`：

```bash
cd ~/spacemit_robot
sudo --user root ./output/staging/bin/install_linglong_service.py --user bianbu --profile full
sudo --user root systemctl start linglong@full.service
```

安装器生成 `linglong@full.service` 和 `linglong@static.service`，只启用选定模式的开机自启，
不立即启动硬件。两种服务互斥，切换时先停止旧进程再配置 CAN、启动新进程。
全身模式开机依次配置 can0–can5（1 Mbps、restart 10 ms、发送队列 100），再调用
`run_linglong.sh --real --profile full`。
只有 driver 和 CAN 配置使用 root；control/HMI 使用指定的普通用户，二维码、
凭据和日志目录与手动启动时相同。全身模式不会自动上电、申请控制权或进入 RL。

首次安装时可附带 `--listen 0.0.0.0 --public-url http://ROBOT_LAN_IP:8765`。两种服务保存相同的手机访问地址；后续切换无需重复填写。升级安装时省略网络参数
会继承已安装服务的设置；首次安装且不传网络参数时才使用 YAML 的 `operator_service` 配置。

```bash
systemctl status 'linglong@*.service' --no-pager
journalctl -u linglong@full.service -b -n 80 --no-pager
run_hmi_tui_linglong.sh
sudo --user root systemctl stop linglong@full.service
sudo --user root systemctl disable linglong@full.service
```

服务运行时，不再运行 `run_linglong.sh --real` 或临时 CAN 配置脚本；可独立打开
TUI、网页或 App。需要手动调试三进程时先停止服务。任一核心进程退出会清理同组进程，
不会自动重启硬件；排查后再手动启动服务。`start/stop` 只影响本次运行；
`enable/disable` 决定下次开机模式，不要同时启用两种模式。安装不会配置 sudo 免密规则。

如果安装过名为 `linglong.service` 的旧服务，先在客户端退到掉电并确保机器人有可靠支撑，然后只执行一次：

```bash
cd ~/spacemit_robot
sudo --user root systemctl stop linglong.service
sudo --user root ./output/staging/bin/install_linglong_service.py --user bianbu
```

安装器备份并移除旧服务，沿用其 static/full 模式及网络地址，启用对应的新服务但不启动。
重新安装时也须先停止运行中的实例；省略 `--profile` 会保留已启用的模式。

## 详细使用

### 固定底座双臂展示

`config/linglong_static.yaml` 用于底座可靠固定本体、双腿不供电且不安装 IMU 的展示。
只控制双臂 14 个关节，不控制腿部或头部。动作复用 `linglong.yaml` 的
`upper_body_actions` 目录，不加载 ONNX，动作文件由 `download_models_linglong.sh` 下载。
双臂标定及限位见 `linglong_static_hardware.yaml`，动作增益采用 `stand_mjlab` 的双臂值。
动作步骤、讲解词和全身模式的节目配置见[动作与讲解编排](docs/booths.md)。

确认底座紧固、双腿断电、手臂和被动腿部周围没有人员或障碍物，客户端退到掉电状态。
服务安装完成后，切换到静态展示并设为下次开机默认：

```bash
sudo --user root systemctl disable --now linglong@full.service
sudo --user root systemctl enable --now linglong@static.service
systemctl status linglong@static.service --no-pager
```

以后开机自动配置 can2/can3，再启动 driver、control 和 HMI，不需要执行 Python、CAN 或 run
脚本，也不需要电脑或 TUI 在线。静态服务描述显示 `fixed-base arms (profile=static)`；
全身服务显示 `full-body RL (profile=full)`。

手机连接 `linglong` Wi-Fi，用语音二维码或 Android App 连接。地址不变时二维码不变。
静态配置启用 `trajectory.prepare_on_start`：反馈有效后自动使能双臂，执行 HOME、ZERO 并进入动作待命，
不自动播放。每次启动前必须清空手臂运动范围。故障或人工停止会中止自动准备，不自动重新上电。
全身模式仍由操作者手动切换，不启用自动准备。

网页下方管理员入口验证 `operator_service.admin_password_hash`，配置只保存带盐摘要。
方块按钮和 TUI `C` 均取消动作并缓慢回到准备姿态，保持使能和增益；回程至少 2 秒，
必要时按最大目标速度 0.6 rad/s 延长。通信、电机及越限保护仍可能安全失能，不能用取消动作替代物理急停。

调试时可在服务运行期间连接 TUI，不要再启动第二套核心进程：

```bash
source build/envsetup.sh
run_hmi_tui_linglong.sh
```

自动准备完成后按 `L` 申请控制权，`A` 选动作，Enter 播放，`C` 取消，左箭头退 DAMP，`F` 失能。
人工停止后需手动按 `DAMP → HOME → ZERO → TRAJECTORY` 恢复，不自动重试。
恢复全身模式时，先退到掉电、恢复全身硬件及相应保护条件，再切换并更新开机默认模式：

```bash
sudo --user root systemctl disable --now linglong@static.service
sudo --user root systemctl enable --now linglong@full.service
```

临时启停某一模式可直接使用 `systemctl start/stop linglong@static.service` 或
`linglong@full.service`，不会改变下次开机设置。两种模式使用相同硬件占用锁，不能同时运行。
静态模式不支持 `--sim`；无硬件检查可运行
`test_trajectory application/native/humanoid_linglong/config/linglong_static.yaml`，该检查只验证
状态和目标生成，不验证机械稳定性或实际电机响应。

无 IMU 时界面显示“未配置”，不提供倾斜保护。物理急停切断电源后手臂仍会下落；
底座必须能承受动作的反作用力，软件限位不能替代机械固定和运动范围检查。

`config/linglong.yaml` 保存通信、FSM 和策略参数，`config/linglong_hardware.yaml` 保存 CAN、IMU、关节映射及硬件标定参数。硬件配置仅适用于匹配的机器人版本和标定结果。

SONIC 使用同一个全身策略跟踪 `sonic_actions` 中选择的参考动作。将灵龙配套的
`encoder.onnx`、`decoder.onnx` 和参考动作目录放入 `policy/sonic/`，
路径与 `config/linglong.yaml` 保持一致。

仿真模型资源和头部 RGB-D 双臂抓放的运行方法见 [resources/README.md](resources/README.md)。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| `[PolicyConfigLoader] ONNX 模型文件不存在` | 检查策略 YAML 中的 `model_path` 与 `policy/` 下的实际文件；已发布到模型库的资源可用 `download_models_linglong.sh` 下载 |
| 进程启动后通信无数据 | 检查 `config/linglong.yaml` 中的 transport 配置，确认通信方式与运行环境一致 |
| `whole_body` 初始化失败 | 检查 CAN、IMU 设备和访问权限，并确认没有其他进程占用硬件 |
| RL 控制不稳定或姿态异常 | 立即退出 RL 并保持吊装，检查策略、关节映射、零位和 IMU 方向是否匹配 |

## 版本与发布

| 版本 | 说明 |
| --- | --- |
| 0.1.0 | 初始版本，支持灵龙 28-DOF MuJoCo 仿真与 K3 实机控制 |

## 贡献方式

欢迎通过 GitHub Issue 或 Pull Request 提交问题与改进。

## License

本仓库源码文件头声明为 Apache-2.0，最终以本目录 `LICENSE` 文件为准。夹爪模型的许可说明见 [resources/README.md](resources/README.md#夹爪资源许可与来源)。
