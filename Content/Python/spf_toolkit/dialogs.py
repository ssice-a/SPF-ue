"""Native UE 5.4 Details Panel Dialogs with real `@unreal.uenum()` dropdowns.

Zero C++ compilation required: exposes clean UE 5.4 native property dialogs with
real enum dropdowns, numbers, checkboxes, and strings for every supported UE-side SPF module.
"""

from __future__ import annotations

try:
    import unreal  # type: ignore
except ImportError:
    unreal = None


def enum_to_ini(val, mapping: dict, default: str) -> str:
    """Convert an `unreal.EnumBase` member (or string) into its exact SPF INI value."""
    if val is None:
        return default
    if isinstance(val, str):
        s = val.strip()
        return mapping.get(s.upper(), s or default)
    name = getattr(val, "name", "")
    if name:
        return mapping.get(str(name).upper(), default)
    s = str(val).rsplit(".", 1)[-1].strip()
    return mapping.get(s.upper(), default)


PHYSICS_PHASE_MAP = {
    "POST": "post",
    "PRE": "pre",
    "BOTH": "both",
    "REPLACE": "replace",
    "AUTO": "auto",
}

ANIM_MODE_MAP = {
    "FULL": "full",
    "LAYERED_BONE": "layered_bone",
    "ADDITIVE": "additive",
    "MORPH_ONLY": "morph_only",
}

COMPONENT_TARGET_MAP = {
    "BODY": "body",
    "FACE": "face",
    "HAIR": "hair",
}

POSE_EXPORT_MODE_MAP = {
    "MORPH": "morph",
    "ANIMVAR": "animvar",
}

KEY_MODIFIER_MAP = {
    "NONE": "None",
    "ALT": "Alt",
    "CTRL": "Ctrl",
    "SHIFT": "Shift",
    "CTRL_ALT": "Ctrl+Alt",
    "CTRL_SHIFT": "Ctrl+Shift",
    "ALT_SHIFT": "Alt+Shift",
    "CTRL_ALT_SHIFT": "Ctrl+Alt+Shift",
}

OPACITY_MODE_MAP = {
    "TRANSLUCENT": "translucent",
    "MASKED": "masked",
}

UI_WIDGET_MODE_MAP = {
    "OVERLAY": "overlay",
    "TAB_CONTENT": "tab_content",
    "SHELL": "shell",
}

UI_INPUT_MODE_MAP = {
    "CURSOR": "cursor",
    "MODAL": "modal",
    "PASSTHROUGH": "passthrough",
    "NONE": "none",
}


def _show_details(title: str, obj) -> bool:
    if unreal is None:
        return True
    try:
        opts = unreal.EditorDialogLibraryObjectDetailsViewOptions()
        opts.set_editor_property("show_object_name", False)
        opts.set_editor_property("allow_search", True)
        return bool(unreal.EditorDialog.show_object_details_view(title, obj, opts))
    except Exception:
        try:
            return bool(unreal.EditorDialog.show_object_details_view(title, obj))
        except Exception:
            return False


if unreal is not None:

    @unreal.uenum()
    class SpfPhysicsPhaseEnum(unreal.EnumBase):
        POST = unreal.uvalue(0, meta=dict(DisplayName="post (游戏物理之后，推荐裙摆/披风)"))
        PRE = unreal.uvalue(1, meta=dict(DisplayName="pre (游戏物理之前，推荐身体约束)"))
        BOTH = unreal.uvalue(2, meta=dict(DisplayName="both (前后两阶段)"))
        REPLACE = unreal.uvalue(3, meta=dict(DisplayName="replace (完全替代原版后处理)"))
        AUTO = unreal.uvalue(4, meta=dict(DisplayName="auto (自动判定)"))

    @unreal.uenum()
    class SpfAnimPlayModeEnum(unreal.EnumBase):
        FULL = unreal.uvalue(0, meta=dict(DisplayName="full (全身覆盖)"))
        LAYERED_BONE = unreal.uvalue(1, meta=dict(DisplayName="layered_bone (分骨骼混合)"))
        ADDITIVE = unreal.uvalue(2, meta=dict(DisplayName="additive (叠加动作)"))
        MORPH_ONLY = unreal.uvalue(3, meta=dict(DisplayName="morph_only (仅形态键曲线)"))

    @unreal.uenum()
    class SpfComponentTargetEnum(unreal.EnumBase):
        BODY = unreal.uvalue(0, meta=dict(DisplayName="body (身体主网格，默认)"))
        FACE = unreal.uvalue(1, meta=dict(DisplayName="face (同角色面部/头部网格 Face01)"))
        HAIR = unreal.uvalue(2, meta=dict(DisplayName="hair (同角色头发网格 Hair01)"))

    @unreal.uenum()
    class SpfPoseExportModeEnum(unreal.EnumBase):
        MORPH = unreal.uvalue(0, meta=dict(DisplayName="morph (生成 [Morph*] 滑条，直接驱动表情形态键)"))
        ANIMVAR = unreal.uvalue(1, meta=dict(DisplayName="animvar (生成 [Parameter*]+[AnimVar*] 驱动自定义 AnimBP)"))

    @unreal.uenum()
    class SpfKeyModifierEnum(unreal.EnumBase):
        NONE = unreal.uvalue(0, meta=dict(DisplayName="None (无修饰键)"))
        ALT = unreal.uvalue(1, meta=dict(DisplayName="Alt +"))
        CTRL = unreal.uvalue(2, meta=dict(DisplayName="Ctrl +"))
        SHIFT = unreal.uvalue(3, meta=dict(DisplayName="Shift +"))
        CTRL_ALT = unreal.uvalue(4, meta=dict(DisplayName="Ctrl+Alt +"))
        CTRL_SHIFT = unreal.uvalue(5, meta=dict(DisplayName="Ctrl+Shift +"))
        ALT_SHIFT = unreal.uvalue(6, meta=dict(DisplayName="Alt+Shift +"))
        CTRL_ALT_SHIFT = unreal.uvalue(7, meta=dict(DisplayName="Ctrl+Alt+Shift +"))

    @unreal.uenum()
    class SpfOpacityModeEnum(unreal.EnumBase):
        TRANSLUCENT = unreal.uvalue(0, meta=dict(DisplayName="translucent (平滑半透明)"))
        MASKED = unreal.uvalue(1, meta=dict(DisplayName="masked (抖动镂空，保留阴影)"))

    @unreal.uenum()
    class SpfUiWidgetModeEnum(unreal.EnumBase):
        OVERLAY = unreal.uvalue(0, meta=dict(DisplayName="overlay (独立浮窗)"))
        TAB_CONTENT = unreal.uvalue(1, meta=dict(DisplayName="tab_content (嵌入 Shell 子页)"))
        SHELL = unreal.uvalue(2, meta=dict(DisplayName="shell (替换主面板外壳)"))

    @unreal.uenum()
    class SpfUiInputModeEnum(unreal.EnumBase):
        CURSOR = unreal.uvalue(0, meta=dict(DisplayName="cursor (显示鼠标，可兼顾操作)"))
        MODAL = unreal.uvalue(1, meta=dict(DisplayName="modal (独占 UI 焦点)"))
        PASSTHROUGH = unreal.uvalue(2, meta=dict(DisplayName="passthrough (仅显示，鼠标穿透)"))
        NONE = unreal.uvalue(3, meta=dict(DisplayName="none (不改变输入模式)"))

    @unreal.uclass()
    class SpfSessionDialog(unreal.Object):
        mod_ini_path = unreal.uproperty(str, meta=dict(DisplayName="当前 mod.ini 路径", Category="SPF 工作区"))
        aurora_mods_dir = unreal.uproperty(str, meta=dict(DisplayName="极光 AuroraMods 目录", Category="SPF 工作区"))
        aurora_mod_subdir = unreal.uproperty(str, meta=dict(DisplayName="热同步目标子文件夹名", Category="SPF 工作区"))
        spf_validate_exe = unreal.uproperty(str, meta=dict(DisplayName="spf_validate.exe 路径", Category="SPF 工作区"))

    @unreal.uclass()
    class SpfAttachDialog(unreal.Object):
        attach_id = unreal.uproperty(str, meta=dict(DisplayName="挂件 ID ([Attach<ID>])", Category="基础挂接"))
        label = unreal.uproperty(str, meta=dict(DisplayName="面板显示名称", Category="基础挂接"))
        mount_bone = unreal.uproperty(str, meta=dict(DisplayName="挂载骨骼 (mount_bone)", Category="基础挂接"))
        copy_pose = unreal.uproperty(bool, meta=dict(DisplayName="跟随骨架姿态 (copy_pose，仅骨骼网格)", Category="基础挂接"))
        visible_expr = unreal.uproperty(str, meta=dict(DisplayName="显隐表达式 (visible=)", Category="基础挂接"))
        loop_anim = unreal.uproperty(str, meta=dict(DisplayName="可选：循环动画路径 (loop_anim)", Category="基础挂接"))
        ppabp = unreal.uproperty(str, meta=dict(DisplayName="可选：挂件后处理物理蓝图 (ppabp)", Category="基础挂接"))
        enable_ground_trace = unreal.uproperty(bool, meta=dict(DisplayName="启用真实地面射线感知 (niagara.ground_trace)", Category="Niagara 粒子"))
        ground_trace_dist = unreal.uproperty(float, meta=dict(DisplayName="射线探测距离 (cm)", Category="Niagara 粒子"))
        ground_trace_interval = unreal.uproperty(float, meta=dict(DisplayName="探测间隔 (秒，推荐 0.05)", Category="Niagara 粒子"))
        niagara_extra_params = unreal.uproperty(str, meta=dict(DisplayName="可选：额外 User 参数覆写 (逗号分隔 key=val)", Category="Niagara 粒子"))

    @unreal.uclass()
    class SpfMaterialOverrideDialog(unreal.Object):
        discovered_params = unreal.uproperty(str, meta=dict(DisplayName="自动扫描到的真实材质参数 (供复制)", Category="材质参数扫描"))
        override_id = unreal.uproperty(str, meta=dict(DisplayName="规则 ID ([MaterialOverride<ID>])", Category="实时材质覆写"))
        slot_index = unreal.uproperty(int, meta=dict(DisplayName="目标材质槽索引 (0-based)", Category="实时材质覆写"))
        when_expr = unreal.uproperty(str, meta=dict(DisplayName="生效条件 (when=)", Category="实时材质覆写"))
        enable_opacity = unreal.uproperty(bool, meta=dict(DisplayName="覆写半透明 (opacity=)", Category="实时材质覆写"))
        opacity_expr = unreal.uproperty(str, meta=dict(DisplayName="透明度值或表达式 (0.0~1.0 或 $var)", Category="实时材质覆写"))
        opacity_mode = unreal.uproperty(SpfOpacityModeEnum, meta=dict(DisplayName="半透明模式 (opacity_mode)", Category="实时材质覆写"))
        scalar_overrides = unreal.uproperty(str, meta=dict(DisplayName="Scalar 覆写 (Param=Val, 逗号分隔)", Category="实时材质覆写"))
        vector_overrides = unreal.uproperty(str, meta=dict(DisplayName="Vector 覆写 (Param=r,g,b,a; 分号分隔)", Category="实时材质覆写"))

    @unreal.uclass()
    class SpfAnimationDialog(unreal.Object):
        anim_id = unreal.uproperty(str, meta=dict(DisplayName="动画 ID ([Animation<ID>])", Category="UE 动画/表情绑定"))
        label = unreal.uproperty(str, meta=dict(DisplayName="面板显示名称", Category="UE 动画/表情绑定"))
        target_component = unreal.uproperty(SpfComponentTargetEnum, meta=dict(DisplayName="目标网格组件 (component=，已自动识别面部)", Category="UE 动画/表情绑定"))
        slot_name = unreal.uproperty(str, meta=dict(DisplayName="动画插槽 (slot=，已自动读取 Montage Slot)", Category="UE 动画/表情绑定"))
        discovered_sections = unreal.uproperty(str, meta=dict(DisplayName="自动扫描到的 Montage Sections (参考)", Category="UE 动画/表情绑定"))
        section_name = unreal.uproperty(str, meta=dict(DisplayName="可选：起始 Montage Section (section=)", Category="UE 动画/表情绑定"))
        play_mode = unreal.uproperty(SpfAnimPlayModeEnum, meta=dict(DisplayName="播放模式 (mode)", Category="UE 动画/表情绑定"))
        hotkey = unreal.uproperty(str, meta=dict(DisplayName="快捷键 (如 F7 / NumPad9 / None)", Category="触发与联动"))
        modifier = unreal.uproperty(SpfKeyModifierEnum, meta=dict(DisplayName="修饰键 (modifier)", Category="触发与联动"))
        stop_on_release = unreal.uproperty(bool, meta=dict(DisplayName="按住播放、松开停止 (stop_on_release)", Category="触发与联动"))
        sync_anim = unreal.uproperty(str, meta=dict(DisplayName="联动动画 ID (sync_anim=，逗号分隔，如 FaceSmile)", Category="触发与联动"))
        when_expr = unreal.uproperty(str, meta=dict(DisplayName="可选：条件自动启停 (when=，如 $group_expr == 1)", Category="触发与联动"))
        loop = unreal.uproperty(bool, meta=dict(DisplayName="循环播放 (loop)", Category="播放参数"))
        rate = unreal.uproperty(float, meta=dict(DisplayName="播放倍速 (rate)", Category="播放参数"))
        blend_in = unreal.uproperty(float, meta=dict(DisplayName="淡入时间 (blend_in)", Category="播放参数"))
        blend_out = unreal.uproperty(float, meta=dict(DisplayName="淡出时间 (blend_out)", Category="播放参数"))
        allow_in_cutscene = unreal.uproperty(bool, meta=dict(DisplayName="剧情中允许播放", Category="播放参数"))

    @unreal.uclass()
    class SpfPoseAssetDialog(unreal.Object):
        discovered_poses = unreal.uproperty(str, meta=dict(DisplayName="扫描到的全部 Pose 通道 (只读)", Category="表情 PoseAsset 扫描"))
        target_component = unreal.uproperty(SpfComponentTargetEnum, meta=dict(DisplayName="目标网格组件 (component=)", Category="表情 PoseAsset 扫描"))
        export_mode = unreal.uproperty(SpfPoseExportModeEnum, meta=dict(DisplayName="导出方式", Category="表情 PoseAsset 扫描"))
        selected_poses = unreal.uproperty(str, meta=dict(DisplayName="可选：仅导出指定 Pose (逗号分隔，留空导出全部)", Category="表情 PoseAsset 扫描"))

    @unreal.uclass()
    class SpfPhysicsDialog(unreal.Object):
        physics_id = unreal.uproperty(str, meta=dict(DisplayName="物理层 ID ([Physics<ID>])", Category="后处理物理蓝图"))
        phase = unreal.uproperty(SpfPhysicsPhaseEnum, meta=dict(DisplayName="执行阶段 (phase)", Category="后处理物理蓝图"))
        priority = unreal.uproperty(int, meta=dict(DisplayName="多 Mod 仲裁优先级 (priority)", Category="后处理物理蓝图"))
        link_tag = unreal.uproperty(str, meta=dict(DisplayName="可选 LinkedAnimGraph 槽 Tag (如 SpfActionLayer)", Category="后处理物理蓝图"))
        when_expr = unreal.uproperty(str, meta=dict(DisplayName="启用条件 (when=)", Category="后处理物理蓝图"))
        allow_when_disabled = unreal.uproperty(bool, meta=dict(DisplayName="允许在游戏暂停后处理时恢复", Category="后处理物理蓝图"))
        reset_on_teleport = unreal.uproperty(bool, meta=dict(DisplayName="传送/切图自动重置惯性", Category="后处理物理蓝图"))
        discovered_spf_vars = unreal.uproperty(str, meta=dict(DisplayName="自动发现的 Spf* 蓝图变量 (只读)", Category="AnimVar 自动接入"))
        generate_anim_vars = unreal.uproperty(bool, meta=dict(DisplayName="为发现的 Spf* 变量自动生成 [AnimVar*]", Category="AnimVar 自动接入"))

    @unreal.uclass()
    class SpfUiWidgetDialog(unreal.Object):
        widget_id = unreal.uproperty(str, meta=dict(DisplayName="界面 ID ([UIWidget<ID>])", Category="自定义 UMG 挂载"))
        mode = unreal.uproperty(SpfUiWidgetModeEnum, meta=dict(DisplayName="挂载模式 (mode)", Category="自定义 UMG 挂载"))
        z_order = unreal.uproperty(int, meta=dict(DisplayName="层级 (z_order，仅 overlay)", Category="自定义 UMG 挂载"))
        input_mode = unreal.uproperty(SpfUiInputModeEnum, meta=dict(DisplayName="输入模式 (input)", Category="自定义 UMG 挂载"))
        hotkey = unreal.uproperty(str, meta=dict(DisplayName="开关快捷键 (overlay 有效，如 Slash)", Category="自定义 UMG 挂载"))
        modifier = unreal.uproperty(SpfKeyModifierEnum, meta=dict(DisplayName="修饰键 (modifier)", Category="自定义 UMG 挂载"))
        visible_expr = unreal.uproperty(str, meta=dict(DisplayName="显示条件 (visible=)", Category="自定义 UMG 挂载"))
        discovered_controls = unreal.uproperty(str, meta=dict(DisplayName="扫描到的 UMG 子控件 (供 bind.* 参考)", Category="零蓝图自动接线"))
        auto_bind_lines = unreal.uproperty(str, meta=dict(DisplayName="bind.* 绑定 (分号分隔，如 Slider_Bust=$morph_bust)", Category="零蓝图自动接线"))


def prompt_session_dialog(state) -> bool:
    if unreal is None:
        return False
    dlg = SpfSessionDialog()
    dlg.set_editor_property("mod_ini_path", state.mod_ini_path)
    dlg.set_editor_property("aurora_mods_dir", state.aurora_mods_dir)
    dlg.set_editor_property("aurora_mod_subdir", state.aurora_mod_subdir)
    dlg.set_editor_property("spf_validate_exe", state.spf_validate_exe)
    if not _show_details("SPF 工作区设置 (选择 mod.ini 与热同步目录)", dlg):
        return False
    state.mod_ini_path = dlg.get_editor_property("mod_ini_path").strip()
    state.aurora_mods_dir = dlg.get_editor_property("aurora_mods_dir").strip()
    state.aurora_mod_subdir = dlg.get_editor_property("aurora_mod_subdir").strip()
    state.spf_validate_exe = dlg.get_editor_property("spf_validate_exe").strip()
    return True
