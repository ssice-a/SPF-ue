"""Streamlined UE 5.4 Editor Menus (LevelEditor.MainMenu.SPF + ContentBrowser Asset Context Menu)."""

from __future__ import annotations

from . import session

try:
    import unreal  # type: ignore
except ImportError:
    unreal = None

_OWNER_NAME = "SpfToolkitMenus"


def _make_py_entry(name: str, label: str, tooltip: str, py_code: str):
    entry = unreal.ToolMenuEntry(
        name=unreal.Name(name),
        type=unreal.MultiBlockType.MENU_ENTRY,
    )
    entry.set_label(unreal.Text(label))
    entry.set_tool_tip(unreal.Text(tooltip))
    entry.set_string_command(
        type=unreal.ToolMenuStringCommandType.PYTHON,
        custom_type=unreal.Name(""),
        string=py_code,
    )
    return entry


def register_menus() -> bool:
    """Register streamlined top-level `SPF` menu and Content Browser right-click `SPF 快捷接入` submenu."""
    if unreal is None:
        return False

    menus = unreal.ToolMenus.get()
    if menus is None:
        return False

    try:
        menus.unregister_owner_by_name(unreal.Name(_OWNER_NAME))
    except Exception:
        pass

    # 1. Top-level Main Menu Bar -> SPF
    main_menu = menus.extend_menu(unreal.Name("LevelEditor.MainMenu"))
    if main_menu is not None:
        spf_menu = main_menu.add_sub_menu(
            owner=unreal.Name(_OWNER_NAME),
            section_name=unreal.Name("Window"),
            name=unreal.Name("SpfToolkitMainMenu"),
            label=unreal.Text("SPF"),
            tool_tip=unreal.Text("Silver Palace Framework (SPF) UE 5.4 Toolkit"),
        )
        if spf_menu is not None:
            spf_menu.add_section(unreal.Name("Workspace"), unreal.Text("工作区与同步"))
            spf_menu.add_menu_entry(
                unreal.Name("Workspace"),
                _make_py_entry(
                    "SpfSession",
                    "选择当前 mod.ini 与热同步目录…",
                    "配置活动 mod.ini、极光 AuroraMods 目录与 spf_validate.exe",
                    "from spf_toolkit import asset_tools; asset_tools.configure_session()",
                ),
            )
            spf_menu.add_menu_entry(
                unreal.Name("Workspace"),
                _make_py_entry(
                    "SpfAudit",
                    "烹制前全量校验 (路径 / 槽位 / 形态键 / 编译器)",
                    "检查 mod.ini 中全部 UE 路径、槽位号、MorphTarget 并调用 spf_validate.exe",
                    "from spf_toolkit import asset_tools; asset_tools.audit_mod_ini_against_ue_assets()",
                ),
            )
            spf_menu.add_menu_entry(
                unreal.Name("Workspace"),
                _make_py_entry(
                    "SpfHotSync",
                    "校验并一键热同步到游戏目录 (F10 热重载)",
                    "先执行全量校验，通过后立即推送到 AuroraMods/<ModDir>/mod.ini",
                    "from spf_toolkit import asset_tools; asset_tools.hot_sync_mod_ini_to_aurora()",
                ),
            )

            spf_menu.add_section(unreal.Name("Stage"), unreal.Text("视口挂件舞台 (WYSIWYG)"))
            spf_menu.add_menu_entry(
                unreal.Name("Stage"),
                _make_py_entry(
                    "SpfSpawnStage",
                    "启动 / 刷新角色与挂件舞台",
                    "在当前关卡生成角色网格 + [Attach*] 挂件（并只读显示 Blender 交互热区供参考）",
                    "from spf_toolkit import viewport_stage; viewport_stage.spawn_or_refresh_stage()",
                ),
            )
            spf_menu.add_menu_entry(
                unreal.Name("Stage"),
                _make_py_entry(
                    "SpfCaptureStage",
                    "捕获视口挂件变换写入 mod.ini",
                    "读取视口中所有 [Attach*] 挂件的精确 UE 厘米偏移/旋转/缩放并无损写入",
                    "from spf_toolkit import viewport_stage; viewport_stage.capture_stage_transforms_to_ini()",
                ),
            )
            spf_menu.add_menu_entry(
                unreal.Name("Stage"),
                _make_py_entry(
                    "SpfClearStage",
                    "清理临时预览舞台 Actor",
                    "删除所有带 SPF_PREVIEW_STAGE 标签的临时预览物体，保持关卡干净",
                    "from spf_toolkit import viewport_stage; viewport_stage.clear_stage()",
                ),
            )

            spf_menu.add_section(unreal.Name("Advanced"), unreal.Text("进阶：自定义 UMG"))
            spf_menu.add_menu_entry(
                unreal.Name("Advanced"),
                _make_py_entry(
                    "SpfGenBfl",
                    "生成 BFL_SpfApi 蓝图函数骨架 (需手补引脚)",
                    "在 /Game/SPF/Core/BFL_SpfApi 创建 11 个空函数图表并列出完整引脚签名供手动补齐",
                    "from spf_toolkit import scaffolds; scaffolds.generate_spf_api_bp()",
                ),
            )

    # 2. Content Browser Right-Click Asset Context Menu -> SPF 快捷接入
    cb_menu = menus.extend_menu(unreal.Name("ContentBrowser.AssetContextMenu"))
    if cb_menu is not None:
        sub = cb_menu.add_sub_menu(
            owner=unreal.Name(_OWNER_NAME),
            section_name=unreal.Name("GetAssetActions"),
            name=unreal.Name("SpfAssetContextSubMenu"),
            label=unreal.Text("SPF 快捷接入"),
            tool_tip=unreal.Text("将当前选中的 UE 资产一键接入 SPF mod.ini（无损合并）"),
        )
        if sub is not None:
            sub.add_section(unreal.Name("Bind"), unreal.Text("按资产类型一键绑定"))
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbTarget",
                    "设为 SPF 目标网格 ([Target*])",
                    "将选中的 SkeletalMesh 精准 /Game/... 路径加入 [TargetMesh]",
                    "from spf_toolkit import asset_tools; asset_tools.add_selected_meshes_as_targets()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbStage",
                    "在视口启动挂件舞台 (SkeletalMesh)",
                    "以当前选中 SkeletalMesh 启动视口实时挂件舞台",
                    "from spf_toolkit import viewport_stage; viewport_stage.spawn_or_refresh_stage()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbAttach",
                    "挂载到角色骨骼并预览 ([Attach*] Niagara/SM/SK)…",
                    "配置挂点/地面射线并直接挂载到视口角色上用 W/E/R 摆位",
                    "from spf_toolkit import viewport_stage; viewport_stage.mount_selected_asset_on_stage()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbMaterial",
                    "扫描材质参数 & 实时覆写 ([MaterialOverride*])…",
                    "读取真实 Scalar/Vector/Texture 参数名并配置半透明或参数覆写",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_material_override()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbPhysics",
                    "绑定后处理物理 ([Physics*] + 扫 Spf* AnimVar)…",
                    "绑定选中的 AnimBlueprint 并自动扫描 Spf* 蓝图变量",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_physics()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbAnim",
                    "绑定动作 / 表情 ([Animation*] 自动读 Slot/Section)…",
                    "绑定选中的 AnimSequence 或 AnimMontage，自动识别面部目标、Slot 与 Montage Sections，支持联动 sync_anim 与按住播放",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_animation()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbPoseAsset",
                    "扫描表情 PoseAsset 生成控制项 ([Morph*] / [AnimVar*])…",
                    "读取 UPoseAsset 中的全部表情 Pose 通道并批量生成面部 [Morph*] 或 [AnimVar*] 滑条",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_pose_asset()",
                ),
            )
            sub.add_menu_entry(
                unreal.Name("Bind"),
                _make_py_entry(
                    "SpfCbMpc",
                    "导出全部真实参数到 [MPC*]",
                    "读取选中的 MaterialParameterCollection 全部标量与向量参数",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_mpc()",
                ),
            )

            sub.add_section(unreal.Name("AdvUmg"), unreal.Text("进阶：自定义 UMG"))
            sub.add_menu_entry(
                unreal.Name("AdvUmg"),
                _make_py_entry(
                    "SpfCbWidget",
                    "绑定自定义 UMG ([UIWidget*])…",
                    "绑定选中的 WBP_* 控件并扫描子控件生成 bind.* 绑定",
                    "from spf_toolkit import asset_tools; asset_tools.bind_selected_widget_blueprint()",
                ),
            )

    menus.refresh_all_widgets()
    session.log_info("已注册精简版 UE 5.4 顶部菜单 [SPF] 与 Content Browser 右键菜单 [SPF 快捷接入]")
    return True
