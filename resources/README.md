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

## 双臂桌面抓放场景（资源预览）

这个场景只提供模型和布局，可以在 MuJoCo 中查看。机型配置没有启用夹爪控制，也没有配套的抓放程序。

### 文件

- `config/linglong_mujoco_picker.yaml`：引用该场景的机型配置，与 RGBD 配置相比只更换了 `scene_xml`。
- `xml/LingLong_L1_V1.4_picker.xml`：在机器人模型上增加头部双目相机、双腕 RGB 相机和简化的平行夹爪。
- `xml/scene_picker.xml`：矩形桌、左右对称的两个自由物体、各物体后方的物理托盘及观察相机。
- `meshes/omni_picker_base.obj`：夹爪底座的可视网格，不用作真实连杆或接触几何。
- `grasp/omnipicker_spec.json`：夹爪参数来源与简化假设；`grasp/meshes/provenance.json`：网格转换、哈希和再分发状态。

不包含视觉识别、相机标定、OMPL 规划、抓放状态机、策略权重和运行时接管功能。

### 布局与相机

单位为米，机器人初始前方为 `+x`，左侧为 `+y`。桌面顶面为 `z=0.900`，桌子中心为 `x=0.700`。

| 元素 | 世界坐标 | 说明 |
| --- | --- | --- |
| 红色方块 | `(0.430, 0.360, 0.927)` | 左侧物体，边长 0.050，质量 0.080 kg |
| 蓝色方块 | `(0.430, -0.360, 0.927)` | 右侧物体，相同尺寸和质量 |
| 左侧托盘 | `(0.520, 0.360, 0.900)` | 与红色物体同一横向通道，底板和四壁均参与碰撞 |
| 右侧托盘 | `(0.520, -0.360, 0.900)` | 与蓝色物体同一横向通道，底板和四壁均参与碰撞 |

物体初始底面离桌面约 2 mm，会在物理仿真中自然落桌；没有 weld、隐藏附着或物体位姿强制跟随。
托盘前壁与对应方块的初始水平间隙为 10 mm，规划夹爪轨迹时需自行检查碰撞。

`head_stereo_left` / `head_stereo_right` 固连在 `head_pitch_link`，基线为 0.060 m；
`left_wrist_rgb` / `right_wrist_rgb` 随对应末端运动；`scene_overview` 仅用于观察。
相机位姿和视场角只用于仿真，不是实机标定结果。场景不发布相机图像。

### 夹爪简化模型

夹爪底座中心与腕部末端中心重合。
每只夹爪使用两个滑动关节、一个平均位移 tendon 驱动和一个同步 equality，开口范围约 0--120 mm。
每只夹爪总质量 0.430 kg，接触几何使用盒体。
模型没有模拟 OmniPicker 的自适应连杆、被动差动和自锁机构，手指摩擦、夹持力、开合时间和 TCP 偏置均为估计值，不能用来判断实物的抓取效果。

### 预览场景

用 MuJoCo 3.4.0 自带的 viewer 查看场景。先在独立 Python 环境中安装 `mujoco==3.4.0`，再从仓库根目录运行：

```bash
python -m mujoco.viewer --mjcf resources/xml/scene_picker.xml
```

viewer 只显示场景，不运行策略或抓放动作。

开发抓放程序时注意：

- 前 28 个 actuator 是身体关节，最后两个是左右夹爪。每只夹爪有两个滑动关节，由一个 tendon 驱动。
- 左夹爪的关节在 `qpos` 中排在右臂之前，两个方块各有一个 free joint。请按关节名称查找状态地址，不要按 `qpos[7+i]` 连续读取。
- 夹爪不要加入策略的 28 轴顺序，也不要为此修改 `num_dof`。

### 夹爪资源许可与来源

夹爪模型来自 OmniPicker 官方手册提供的 `robot_description.zip`，包内 `package.xml` 声明许可证为 Apache-2.0，声明文件保存在 [robot_description.package.xml](grasp/meshes/license_evidence/robot_description.package.xml)。官方包没有单独的 LICENSE 或 NOTICE 文件，Apache-2.0 全文见仓库根目录的 [LICENSE](../LICENSE)。

`omni_picker_base.obj` 由官方 STL 转换，顶点没有简化或改动。下载地址、文件 SHA256 和转换参数见 [provenance.json](grasp/meshes/provenance.json) 和 [omnipicker_spec.json](grasp/omnipicker_spec.json)。再分发时请保留来源、版权和许可声明。
