# LingLong L1 V1.4 resources

## 文件说明

| 文件 | 内容 |
| --- | --- |
| `urdf/LingLong_L1_V1.4.urdf` | 机器人 URDF，基座为 floating base |
| `meshes/` | 29 个 STL 网格 |
| `xml/LingLong_L1_V1.4.xml` | MuJoCo 模型，包含 28 个 actuator |
| `xml/scene.xml` | SDK 加载入口，包含机器人和地面 |

## 模型参数与限制

- 模型有 28 个 actuator，顺序与 URDF 关节一致。`nq=35`、`nv=34`、`nu=28`，总质量约 62 kg。
- 关节 armature 按所装电机设置，足底接触参数与训练模型一致。没有设置关节 damping 和 frictionloss。
- 碰撞几何放在默认不显示的 geom group 3，窗口默认只显示 group 1 的外观网格。
- 模型没有定义 IMU 和足底接触传感器，SDK 从仿真状态读取机身姿态。
- 踝部按单关节建模，没有模拟实机的双电机并联机构。

CAN、IMU、关节映射和标定参数不属于模型资源，见 `config/linglong_hardware.yaml`。

## 双臂桌面抓放场景

场景、模型和布局如下，运行方法见[头部 RGB-D 双臂抓放](#头部-rgb-d-双臂抓放)。

### 文件

- `config/linglong_mujoco_picker.yaml`：抓放任务的机型配置，只含 `sonic` 策略。
- `xml/LingLong_L1_V1.4_picker.xml`：在机器人模型上增加头部双目相机、头部 RGB-D 相机 `head_d457`、双腕 RGB 相机和简化的平行夹爪。
- `xml/scene_picker.xml`：矩形桌、左右对称的两个自由物体、各物体后方的物理托盘及观察相机，并单独设置足底与地面的接触参数。
- `meshes/omni_picker_base.obj`：夹爪底座的可视网格，不用作真实连杆或接触几何。
- `grasp/sonic_stand/`：SONIC 的单帧站立参考，由配置中的 `zero_target_pos` 按模型关节顺序生成，速度为零，机身姿态为单位四元数。
- `grasp/omnipicker_spec.json`：夹爪参数来源与简化假设；`grasp/meshes/provenance.json`：网格转换、哈希和再分发状态。

### 布局与相机

单位为米，机器人初始前方为 `+x`，左侧为 `+y`。桌面顶面为 `z=0.900`，桌子中心为 `x=0.640`。

| 元素 | 世界坐标 | 说明 |
| --- | --- | --- |
| 红色方块 | `(0.370, 0.360, 0.927)` | 左侧物体，边长 0.050，质量 0.080 kg |
| 蓝色方块 | `(0.370, -0.360, 0.927)` | 右侧物体，相同尺寸和质量 |
| 左侧托盘 | `(0.460, 0.360, 0.900)` | 与红色物体同一横向通道，底板和四壁均参与碰撞 |
| 右侧托盘 | `(0.460, -0.360, 0.900)` | 与蓝色物体同一横向通道，底板和四壁均参与碰撞 |

物体初始底面离桌面约 2 mm，会在物理仿真中自然落桌；没有 weld、隐藏附着或物体位姿强制跟随。
托盘前壁与对应方块的初始水平间隙为 10 mm，规划夹爪轨迹时需自行检查碰撞。

`head_stereo_left` / `head_stereo_right` 固连在 `head_pitch_link`，基线为 0.060 m；
`left_wrist_rgb` / `right_wrist_rgb` 随对应末端运动；`scene_overview` 仅用于观察。
相机位姿和视场角只用于仿真，不是实机标定结果。抓放任务只使用 `head_d457`，在配置的 `simulation.mujoco.cameras` 中登记为 `ego_view`。
driver 直接取它的彩色图和深度图，彩色图同时发布到 `tcp://127.0.0.1:5580`，`vla_runtime` 等进程可以订阅同一路画面。

### 夹爪简化模型

夹爪底座中心与腕部末端中心重合。
每只夹爪使用两个滑动关节和一个同步 equality，执行器驱动其中一个关节，开口范围约 0--120 mm。
每只夹爪总质量 0.430 kg，接触几何使用盒体。
模型没有模拟 OmniPicker 的自适应连杆、被动差动和自锁机构，手指摩擦、夹持力、开合时间和 TCP 偏置均为估计值，不能用来判断实物的抓取效果。

### 预览场景

用 MuJoCo 3.4.0 自带的 viewer 查看场景。先在独立 Python 环境中安装 `mujoco==3.4.0`，再从仓库根目录运行：

```bash
python -m mujoco.viewer --mjcf resources/xml/scene_picker.xml
```

viewer 只显示场景，不运行策略或抓放动作。

开发抓放程序时注意：

- 前 28 个 actuator 是身体关节，最后两个是左右夹爪。每只夹爪有两个滑动关节，执行器驱动 `*_gripper_positive_joint`，另一个由 equality 同步。
- 左夹爪的关节在 `qpos` 中排在右臂之前，两个方块各有一个 free joint。请按关节名称查找状态地址，不要按 `qpos[7+i]` 连续读取。
- 夹爪不要加入策略的 28 轴顺序，也不要为此修改 `num_dof`。

### 头部 RGB-D 双臂抓放

机器人用头部 RGB-D 相机找到红、蓝方块，左臂把红块放进左侧托盘，右臂把蓝块放进右侧托盘，然后双臂收回。
两只托盘都是灰色，靠槽位标记区分：红块对应左侧的绿色标记，蓝块对应右侧的青色标记。
腿部由 SONIC 策略控制，头部和双臂由 `humanoid_common` 的 driver 控制，不使用腕部相机。

运行前准备：

1. 编译 `humanoid_common` 时加上 `-DHUMANOID_ENABLE_VISUAL_GRASP=ON`。
   抓放任务仅支持 x86，依赖 OMPL 和 ProxSuite。
2. 用 `scripts/download_models_linglong.sh` 下载模型，本任务使用 `policy/sonic/encoder.onnx` 和 `policy/sonic/decoder.onnx`。

在三个终端依次启动，`<构建目录>` 为 `humanoid_common` 的构建目录：

```bash
<构建目录>/driver_runtime config/linglong_mujoco_picker.yaml
<构建目录>/control_runtime config/linglong_mujoco_picker.yaml
<构建目录>/hmi_runtime config/linglong_mujoco_picker.yaml --sim
```

操作顺序为 `HOME`、`ZERO`、`RL`。悬挂高度使 `ZERO` 姿态的双脚刚好接触地面。
进入 `RL` 后机器人只站立。在 HMI 的 ACTION 中选择“双臂抓放”开始，过程记录在日志目录的 `visual_grasp` 和 `head_rgbd` 数据中。

- 抓放期间双臂刚度提高到策略的 3 倍，阻尼为策略的 √3 倍，其中肩俯仰和腕俯仰为 2√3 倍，结束后恢复，数值见配置中的 `arm_kp`、`arm_kd`。
- 抓放期间速度指令清零，其他动作、策略切换和坐下请求被拒绝。
- 完成后头部和双臂平滑交还给策略，不用退出 `RL` 就能再次选择。已经在对应托盘里的方块会跳过。
- 取消时手中没有方块，双臂收回后结束。手中有方块，先把它放进托盘，再收回双臂。
- 手臂伸出前或收回后失败，头部和双臂直接交还给策略，动作状态为 `REJECTED`。
- 手臂伸出后失败，双臂保持当前姿态和夹持，动作状态为 `HOLDING`。此时取消，手中没有方块就收回双臂，手中有方块则继续夹住。
- 失败原因写入 control 的日志。

该动作由 `behavior_manager.driver_tasks` 登记，`policies` 列出已验证能在抓放期间站稳的策略，目前只有 `sonic`。

相机是无噪声的仿真 RGB-D，方块和托盘标记按颜色识别，夹爪是平行夹爪代理模型，结果不能代表真机。

### 夹爪资源许可与来源

夹爪模型来自 OmniPicker 官方手册提供的 `robot_description.zip`，包内 `package.xml` 声明许可证为 Apache-2.0，声明文件保存在 [robot_description.package.xml](grasp/meshes/license_evidence/robot_description.package.xml)。官方包没有单独的 LICENSE 或 NOTICE 文件，Apache-2.0 全文见仓库根目录的 [LICENSE](../LICENSE)。

`omni_picker_base.obj` 由官方 STL 转换，顶点没有简化或改动。下载地址、文件 SHA256 和转换参数见 [provenance.json](grasp/meshes/provenance.json) 和 [omnipicker_spec.json](grasp/omnipicker_spec.json)。再分发时请保留来源、版权和许可声明。
