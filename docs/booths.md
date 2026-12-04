# 换展台：运营和 AI 的配置入口

先确认使用 **STATIC 固定基座**还是 **FULL 论坛**。拿到主办方的节目单再动手：每一步的名称、手势或参考动作、触发方式、讲解词或音频、顺序和结束条件。不从上一场演出推断下一场也要五步。

## STATIC：每个展台一份 YAML

1. 复制 `config/booths/template.yaml` 为同目录下的新文件。在 `steps` 中按现场顺序增删整项，网页据此生成按钮。默认迎宾展台是两步；互动模板是三步，第一步和第三步可以用同一个动作。
2. 每步一个不会复用的 `id`（小写字母、数字、短横线或下划线）；`label` 是给人看的按钮标题，`action` 必须在当前 STATIC 轨迹目录中。用 `aliases` 明确列出允许触发的完整文字或口令，拒绝歧义；不使用子串匹配。讲解词 `text` 单行，留空表示只做动作。不要把产品名、具体动作键或中文口令加入 common 源码。
3. 在 `config/linglong_static.yaml` 的 `operator_service.booth_profile` 选择该文件（相对于机型 YAML），并重启对应 HMI。普通展台复用上游动作包和默认 `trajectory.catalog_file/catalog`。
4. 管理员登录、持有控制权、状态在线且处于 TRAJECTORY 时，点击按钮、提交完整文字或按住说话。录音在本机识别，不经过聊天。控制器确认受理动作后才发讲解；讲解失败不会重推动作。STATIC 不自动轮播，不自动接管。语音配置见 [语音说明](voice.md)。
5. 核对按钮次序、各别名、否定句、失权和停机后的行为。先在非硬件环境核对配置和协议；动作空间和音量由现场人员复核。

## 重现 K3 大会五步

`config/booths/k3_conference.yaml` 保留迎宾、进迭时空、K3、V100、展台活动五步。若要启用，在 **同一份 STATIC 机型 YAML** 设置以下三个现有/新增配置键（合入已有节点，不要新增重复 YAML 键）：

| 键 | 值 |
|---|---|
| `operator_service.booth_profile` | `booths/k3_conference.yaml` |
| `behavior_manager.trajectory.catalog_file` | `booths/k3_actions.yaml` |
| `behavior_manager.trajectory.catalog` | `k3_actions` |

专场目录只列这五个动作。迎宾动作按仓库原流程下载 `wave_under_head.npz`，其余四个 14 轴轨迹随本仓提供。不能拿左右指引轨迹在不同摆位直接换台；先确认展柜和观众站位。回到通用迎宾展台时，恢复 `booths/welcome.yaml` 和原有 `linglong.yaml / upper_body_actions`。

## FULL：节目单单独维护

FULL 论坛的节目和 STATIC 手势分开：每段绑定已经注册的 SuperMimic 参考动作和对应音频，确认动作、音频均结束才进入下一段。变更顺序、音频或下一场主题时修改机型节目单，不在网页添加展会名称。切换模式后重新配对、登录和接管；不要延用上一模式的待执行步骤。

节目入口为 `resources/forum/program.json`。当前为「主动迎宾 → 论坛介绍 → 论坛引导」；迎宾音乐在动作确认播放后等 2 秒。单段播放到此为止；循环模式等待**同一请求**的动作结束、WAV 播放进程正常退出，再等 5 秒开始下一段。取消、失权、失联或播放失败都不会进入下一段。恢复后由工作人员重新开始。

新增节目时先在 FULL 的 `forum_actions` 登记动作；保留中立 `standby`，不要把第一段作为默认动作。每段在 JSON 中给出 action、label、同目录的 PCM WAV、SHA-256 和可选 delay_s。使用已有动作仅改节目单和音频；新动作另补参考 NPZ。三段源自 K3 论坛定稿，迎宾使用 D01 正式播报，引导使用肩后收 25° 版。迁移到上游时将 K3 关节偏移恢复为绝对角度，保留速度和基座高度，根节点索引为 0。策略模型沿用机型下载流程。

配置检查：`python3 -m unittest discover -s tests -p test_booth_profiles.py`。安装 common 后可运行 `test_trajectory config/linglong_static.yaml`；启用大会目录时对实际选用的机型 YAML 再跑一次。FULL 的 `test_policy_adapter config/linglong.yaml "$PWD" supermimic` 需要已下载的两个 ONNX。它们使用真实读入路径，但不代表电机、现场摆位或扬声器已验收。
