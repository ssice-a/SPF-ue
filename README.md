# SPF-ue (SpfToolkit)

> 🚧 **开发中（Work in Progress）**：本仓库目前处于早期搭建阶段，仅包含 UE 5.4 编辑器插件基础结构与 Python 辅助脚本，完整编辑器工具链尚未完善，暂不建议用于正式生产。

面向 [SPF（Silver Palace Framework）](https://github.com/ssice-a/SPF) 的 Unreal Engine 5.4 编辑器辅助插件，用于简化《白银之城》Mod 的蓝图、物理、粒子特效、自定义 UMG 面板与 `mod.ini` 对接制作流程。

---

## 关联仓库

- 核心运行时插件：[ssice-a/SPF](https://github.com/ssice-a/SPF)
- Blender 辅助插件（开发中）：[ssice-a/SPF-blender](https://github.com/ssice-a/SPF-blender)

---

## 规划功能

- [x] UE 5.4 Editor 插件框架（`SpfToolkit.uplugin`）与编辑器 Python 入口
- [x] `BFL_SpfApi` 纯蓝图空壳函数库一键生成脚本与 `WBP_*` Shell 模板复制辅助
- [ ] 可视化编辑器工具面板（Editor Utility Widget）：一键校验 SkeletalMesh 槽位、MorphTarget、PPABP 与 `mod.ini` 联动
- [ ] `UnifiedPPABP` / `SpfActionLayer` / `Spf*` AnimVar 蓝图变量模板自动生成
- [ ] Niagara 地面射线感知（`User.SpfGroundOffsetZ` / `User.SpfGroundNormal` / `User.SpfHasGround`）参数一键接入
- [ ] 面向《白银之城》IoStore（`.pak` / `.utoc` / `.ucas`）的一键烹制与 SPF 校验流水线

---

## 目录结构

```text
SPF-ue/
├── SpfToolkit.uplugin                  # UE 5.4 编辑器插件描述文件
├── Content/
│   └── Python/
│       ├── init_unreal.py              # UE 5.4 启动自动加载入口
│       ├── generate_spf_api_bp.py      # 生成纯蓝图 BFL_SpfApi 空壳库
│       └── prepare_shell_modhub.py     # 无损复制 WBP_ModHub Shell 模板
├── README.md
└── LICENSE
```

## 临时开发预览安装（UE 5.4）

1. 将本仓库克隆或复制到你的 UE 5.4 工程目录下：`<Project>/Plugins/SpfToolkit/`。
2. 在 UE 5.4 编辑器中确保启用了内置插件 **Python Editor Script Plugin**，重启编辑器即可加载。

## 许可

基于 [MIT License](LICENSE) 开源。仓库不包含任何游戏本体资源。
