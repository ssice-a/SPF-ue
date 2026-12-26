# SPF-ue (SpfToolkit)

面向 [SPF（Silver Palace Framework）](https://github.com/ssice-a/SPF) 的 **Unreal Engine 5.4 零编译编辑器插件**，纯内置 Python + UE 5.4 原生 `ToolMenus` / `@unreal.uenum()` 下拉对话框 / 视口挂件舞台实现，无需编译 C++ 即可放入任意蓝图工程使用。

与 [SPF-blender](https://github.com/ssice-a/SPF-blender) 共享同一份**无损节级合并 `mod.ini` 引擎**，职责严格划分互不打架：

- **Blender 端**：服装切换组、形态键滑块、3D 骨骼交互热区。
- **UE 端（本插件）**：目标网格 `[Target*]`、挂件与 Niagara 摆位 `[Attach*]`、材质参数覆写 `[MaterialOverride*]`、后处理物理 `[Physics*]`/`[AnimVar*]`、动作与面部表情 `[Animation*]`/`PoseAsset`、`[MPC*]` 与烹制前全量校验。

---

## 核心功能（顶部菜单 `SPF` + Content Browser 右键 `SPF 快捷接入`）

### 1. Content Browser 右键一键接入（原生枚举下拉，零手敲 `/Game/...` 路径）
- **`SkeletalMesh`** → 一键加入 `[Target*]` 目标网格 / 启动视口挂件舞台 / 扫描材质槽参数。
- **`NiagaraSystem` / `StaticMesh` / `SkeletalMesh`** → 挂件 `[Attach*]` 并挂载到视口角色上用 **W / E / R** 摆位（支持一键开启 `niagara.ground_trace` 真实地面射线感知）。
- **`Material` / `MaterialInstance` / `SkeletalMesh`** → 读取真实 Shader 的 Scalar / Vector / Texture 参数名，配置 `[MaterialOverride*]` 的半透明（原生下拉框）与 Scalar / Vector 参数覆写。
- **`AnimBlueprint`** → 绑定 `[Physics*]`（原生 `phase` 下拉框）并自动扫描公开的 `Spf*` Float/Vector 蓝图变量一键生成 `[AnimVar*]`。
- **`AnimSequence` / `AnimMontage`** → 自动识别面部/头发目标组件（`component=body|face|hair`）、读取 Montage 真实 Slot 名与全部 Sections（`section=`），支持按住播放（`stop_on_release`）、动作-表情联动（`sync_anim`）与条件启停（`when=`）。
- **`PoseAsset`** → 一键扫描全部面部/表情 Pose 通道并批量生成 `[Morph*]` 或 `[Parameter*]`+`[AnimVar*]` 滑条。
- **`MaterialParameterCollection`** → 自动读取全部真实 Scalar 与 Vector 参数导出 `[MPC*]`。
- **进阶（自定义 UMG）**：右键 `WBP_*` 绑定 `[UIWidget*]`（`overlay` / `tab_content` / `shell`，支持 `bind.*` 自动接线）；顶部进阶菜单提供 `BFL_SpfApi` 蓝图骨架生成（并附完整 11 函数签名表供手补引脚）。

### 2. UE 视口挂件舞台（WYSIWYG Attachment Stage）
- **启动 / 刷新舞台**：在关卡中生成带 `SPF_PREVIEW_STAGE` 标签的预览角色与全部 `[Attach*]`（同时只读显示 Blender 写的 `[Interact*]` 球体/胶囊供空间参考，绝不覆盖 Blender 热区）。
- **捕获变换写回 `mod.ini`**：在真实 UE 灯光与粒子下用 **W / E / R** 摆好挂件 → 一键回写精确 UE 厘米 `offset=`。
- **一键清理舞台**：随时清除临时预览 Actor，绝不污染正式关卡。

### 3. 烹制前全量校验 & 一键热同步游戏（F10）
- **烹制前全量校验**：跨校 `mod.ini` 与真实 UE 资产（`/Game/...` 存在性、槽位索引越界、MorphTarget 名称匹配）+ 自动调用 `spf_validate.exe`。
- **校验并一键热同步**：全量校验通过后直接写入 `AuroraMods/<子目录>/mod.ini`，运行中的游戏自动 `F10` 热重载。

---

## 安装（UE 5.4，零编译）

1. 将本仓库复制到你的 UE 5.4 工程目录下：`<Project>/Plugins/SpfToolkit/`。
2. 打开工程即可自动启用内置 **Python Editor Script Plugin** 与 **Editor Scripting Utilities**，顶部菜单栏出现 **`SPF`**，Content Browser 右键出现 **`SPF 快捷接入`**。

## 关联仓库

- 核心运行时插件：[ssice-a/SPF](https://github.com/ssice-a/SPF)
- Blender 辅助插件：[ssice-a/SPF-blender](https://github.com/ssice-a/SPF-blender)

## 许可

基于 [MIT License](LICENSE) 开源。仓库不包含任何游戏本体资源。
