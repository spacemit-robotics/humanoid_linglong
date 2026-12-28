# 动作与讲解编排

灵龙可以按编排好的内容做动作和说话，不需要改代码。两种运行模式的编排方式不同：

| 模式 | 播放方式 | 配置文件 |
| --- | --- | --- |
| 固定底座（static） | 分步播放。每步一个双臂动作，可以配一段讲解词，由按钮或口令触发 | `config/booths/*.yaml` |
| 全身（full） | 单段或循环播放。每段一个全身动作和一段音频 | `resources/forum/program.json` |

## 固定底座：分步播放

### 编写步骤

复制 `config/booths/template.yaml` 为同目录下的新文件，按播放顺序填写 `steps`，例如：

```yaml
title: 动作示例
steps:
  - id: greeting
    label: 打招呼
    action: wave_under_head
    aliases: [打招呼, 挥挥手]
    text: 大家好，我是灵龙。
  - id: thanks
    label: 致谢
    action: right_hand_on_heart
    aliases: [致谢]
    text: 谢谢大家。
```

`title` 是网页上显示的标题，每一步的字段如下：

| 字段 | 说明 |
| --- | --- |
| `id` | 步骤标识，不能重复，只用小写字母、数字、短横线或下划线 |
| `label` | 按钮上的名称 |
| `action` | 动作键，须在当前动作目录中。不同步骤可以用同一个动作 |
| `aliases` | 触发这一步的口令，不同步骤不能重复 |
| `text` | 讲解词，写成一行。留空则只做动作 |

然后在 `config/linglong_static.yaml` 中把 `operator_service.booth_profile` 改为新文件的路径（相对 `config/`），重启 HMI。

### 播放

在网页上登录管理员并接管控制权，等状态变为 TRAJECTORY，再用以下任一方式触发步骤：

- 点击步骤按钮。
- 输入口令，点「执行口令」。
- 按住录音按钮说出口令，松开后识别。

口令须整句一致，大小写、空格和句末标点不影响匹配。每次触发只播放一步，不会自动进入下一步。

机器人接受动作后才开始讲解。讲解失败时可以点「仅重试讲解」，不会重复动作。讲解和录音默认关闭，启用方法见[可选功能](voice.md#可选功能)。

### 更换动作目录

默认使用 `config/linglong.yaml` 的 `upper_body_actions`，动作文件由 `download_models_linglong.sh` 下载。

`config/booths/k3_actions.yaml` 是另一组动作，包含胸前挥手、胸前开合、指引左侧、指引右侧和指引两侧。要使用这组动作，修改 `config/linglong_static.yaml` 中已有的两个键：

| 键 | 默认值 | 改为 |
| --- | --- | --- |
| `behavior_manager.trajectory.catalog_file` | `linglong.yaml` | `booths/k3_actions.yaml` |
| `behavior_manager.trajectory.catalog` | `upper_body_actions` | `k3_actions` |

步骤文件里的 `action` 也要换成这组动作的键。指引动作的方向是固定的，使用前先确认手臂指向是否合适。

## 全身模式：连续播放

节目由 `resources/forum/program.json` 定义，按顺序列出每一段的动作和音频：

| 字段 | 说明 |
| --- | --- |
| `policy` | 播放动作的策略，须与当前策略一致 |
| `interval_s` | 循环播放时两段之间的间隔，1～120 秒 |
| `steps[].action` | 动作键，须在 `config/linglong.yaml` 的 `forum_actions` 中，同一节目内不能重复 |
| `steps[].label` | 网页上显示的名称 |
| `steps[].file` | 音频文件，与 `program.json` 放在同一目录。格式为 16 位 PCM WAV，不超过 120 秒和 16 MiB |
| `steps[].sha256` | 音频文件的 SHA-256，用 `sha256sum <文件>` 计算 |
| `steps[].delay_s` | 动作开始后等待多少秒再播放音频，0～10 秒，默认 0 |

使用新动作时，把参考动作 NPZ 登记到 `forum_actions`。`default_action` 保持为 `standby`。

节目播放默认关闭，启用方法见[可选功能](voice.md#可选功能)。启用后在网页上登录管理员并接管控制权，选择起始段，再点「播放本段」或「循环节目」。动作和音频都结束后才会进入下一段。取消动作、失去控制权、断线或播放失败时节目停止，需要手动重新开始。

## 检查配置

以下命令在本仓库目录执行，不连接硬件。`test_trajectory` 和 `test_policy_adapter` 随 `humanoid_common` 安装。

```bash
python3 -m unittest discover -s tests -p test_booth_profiles.py
test_trajectory config/linglong_static.yaml
test_policy_adapter config/linglong.yaml "$PWD" supermimic   # 全身模式，需要先下载策略模型
```

这些命令只检查配置和动作文件。首次在实机上播放前，先清空手臂活动范围，逐步确认动作和音量。
