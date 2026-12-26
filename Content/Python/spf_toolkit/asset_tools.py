"""Context-aware UE 5.4 asset binding tools, real shader/BP/UMG inspection, Pre-Cook Audit & live hot-sync."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import List, Tuple

from . import dialogs, session
from .spf_ini_io import (
    MANAGED_TAG_UE,
    IniDocument,
    IniSection,
    fmt_float,
    hot_deploy_mod_ini,
    load_ini_file,
    normalize_ue_path,
    save_ini_file,
    slugify,
    validate_mod_ini,
)

try:
    import unreal  # type: ignore
except ImportError:
    unreal = None


def configure_session() -> bool:
    st = session.load_session()
    if dialogs.prompt_session_dialog(st):
        session.save_session(st)
        session.log_info(f"SPF 工作区已更新: mod.ini={st.mod_ini_path}")
        return True
    return False


def ensure_mod_header(doc: IniDocument, fallback_id: str) -> None:
    if doc.find_section("Mod") is None:
        m = IniSection(name="Mod")
        m.set("format", "1")
        m.set("id", slugify(fallback_id, "MyCharacter_SPF"))
        m.set("name", fallback_id or "Custom Character Mod")
        m.set("version", "1.0.0")
        m.set("type", "mod")
        doc.sections.insert(0, m)


def add_selected_meshes_as_targets() -> bool:
    """Bind one or more Content Browser selected SkeletalMeshes into [Target*] with exact /Game/... paths."""
    if unreal is None:
        return False
    meshes = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.SkeletalMesh)
    if not meshes:
        session.show_dialog_message("SPF 目标网格", "请先在 Content Browser 中选中至少一个 SkeletalMesh 资产。", is_error=True)
        return False

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, meshes[0].get_name())

    tsec = doc.find_section("TargetMesh")
    if tsec is None:
        tsecs = doc.find_sections_by_prefix("Target")
        tsec = tsecs[0] if tsecs else IniSection(name="TargetMesh")
        if not tsecs:
            doc.sections.insert(1, tsec)

    existing_paths: List[str] = []
    for tok in tsec.get_multiline_joined("meshes", ",").split(","):
        p = normalize_ue_path(tok)
        if p and p not in existing_paths:
            existing_paths.append(p)

    added = 0
    for sk in meshes:
        p = normalize_ue_path(sk.get_path_name())
        if p and p not in existing_paths:
            existing_paths.append(p)
            added += 1

    if len(existing_paths) == 1:
        tsec.set("meshes", existing_paths[0])
    else:
        tsec.set("meshes", "", [p + ("," if i < len(existing_paths) - 1 else "") for i, p in enumerate(existing_paths)])

    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF 目标网格已更新",
        f"新增 {added} 个目标网格（总计 {len(existing_paths)} 个），已写入:\n{saved}\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def detect_component_target_from_path(asset_name: str, asset_path: str = "") -> str:
    """Heuristically classify whether an animation or pose asset targets body, face, or hair."""
    combined = f"{asset_name} {asset_path}".lower()
    if any(tok in combined for tok in ("face", "facial", "plotedit/facial", "_es_", "_esm_", "_ea_", "blink", "eyelid", "mouth", "lip", "emo_")):
        return "face"
    if "hair" in combined and "body" not in combined:
        return "hair"
    return "body"


def build_animation_section(
    anim_id: str,
    label: str,
    asset_path: str,
    *,
    component: str = "body",
    play_mode: str = "full",
    slot_name: str = "DefaultSlot",
    section_name: str = "",
    hotkey: str = "None",
    modifier: str = "None",
    stop_on_release: bool = False,
    sync_anim: str = "",
    when_expr: str = "",
    loop: bool = False,
    rate: float = 1.0,
    blend_in: float = 0.2,
    blend_out: float = 0.2,
    allow_in_cutscene: bool = False,
) -> IniSection:
    """Pure-Python builder for [Animation*] sections (shared by UE editor dialog and offline tests)."""
    aid = slugify(anim_id, "Anim")
    sec = IniSection(name=f"Animation{aid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("label", label.strip() or aid)
    comp = (component or "body").strip().lower()
    if comp in ("face", "head", "hair"):
        sec.set("component", "face" if comp == "head" else comp)
    sec.set("asset", normalize_ue_path(asset_path))
    sec.set("mode", (play_mode or "full").strip().lower())
    sec.set("slot", (slot_name or "DefaultSlot").strip() or "DefaultSlot")
    if section_name.strip():
        sec.set("section", section_name.strip())
    hk = (hotkey or "").strip()
    if hk and hk.lower() != "none":
        sec.set("key", hk)
        mk = (modifier or "").strip()
        if mk and mk.lower() != "none":
            sec.set("modifier", mk)
    if stop_on_release:
        sec.set("stop_on_release", "true")
    sync_tokens = [tok.strip() for tok in (sync_anim or "").split(",") if tok.strip()]
    if sync_tokens:
        sec.set("sync_anim", ", ".join(sync_tokens))
    when_txt = (when_expr or "").strip()
    if when_txt:
        sec.set("when", when_txt)
        if loop:
            sec.set("auto", "true")
    sec.set("loop", "true" if loop else "false")
    sec.set("rate", fmt_float(rate, 3))
    sec.set("blend_in", fmt_float(blend_in, 3))
    sec.set("blend_out", fmt_float(blend_out, 3))
    sec.set("allow_in_cutscene", "true" if allow_in_cutscene else "false")
    return sec


def _export_asset_t3d_text(asset) -> str:
    """Export an in-memory UE asset to temporary T3D text for reliable Blueprint/UMG/Montage inspection."""
    if unreal is None or asset is None:
        return ""
    tmp_path = ""
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="spf_ue_", suffix=".T3D")
        os.close(fd)
        task = unreal.AssetExportTask()
        task.set_editor_property("object", asset)
        task.set_editor_property("filename", tmp_path)
        task.set_editor_property("automated", True)
        task.set_editor_property("prompt", False)
        task.set_editor_property("replace_identical", True)
        task.set_editor_property("selected", False)
        obj_exporter_cls = getattr(unreal, "ObjectExporterT3D", None)
        if obj_exporter_cls is not None:
            try:
                task.set_editor_property("exporter", obj_exporter_cls())
            except Exception:
                pass
        if unreal.Exporter.run_asset_export_task(task) and os.path.isfile(tmp_path):
            return Path(tmp_path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return ""


def parse_t3d_montage_slots(t3d_text: str) -> List[str]:
    """Extract unique SlotName values from an AnimMontage T3D export."""
    slots: List[str] = []
    for m in re.finditer(r'SlotName\s*=\s*"([^"]+)"', t3d_text or ""):
        sn = m.group(1).strip()
        if sn and sn not in slots:
            slots.append(sn)
    return slots


def parse_t3d_spf_vars(t3d_text: str) -> List[Tuple[str, bool]]:
    """Extract exact PascalCase `Spf*` Blueprint NewVariables from an AnimBlueprint T3D export.

    Returns list of `(VarName, is_vector)` tuples matching UE reflection property names 1:1.
    """
    found: List[Tuple[str, bool]] = []
    seen: set = set()
    for line in (t3d_text or "").splitlines():
        if "NewVariables(" not in line or "VarName=" not in line:
            continue
        vm = re.search(r'VarName\s*=\s*"([^"]+)"', line)
        if not vm:
            continue
        vname = vm.group(1).strip()
        if not vname.lower().startswith("spf") or vname.lower() in seen:
            continue
        cat_m = re.search(r'PinCategory\s*=\s*"([^"]+)"', line)
        cat = cat_m.group(1).lower() if cat_m else ""
        if cat in ("real", "float", "double", "int", "int64", "bool", "byte"):
            seen.add(vname.lower())
            found.append((vname, False))
        elif cat == "struct" and re.search(r'Vector|LinearColor', line, re.IGNORECASE):
            seen.add(vname.lower())
            found.append((vname, True))
    return found


def parse_t3d_umg_widgets(t3d_text: str) -> List[str]:
    """Extract interactive UMG Designer child widget names from a WidgetBlueprint T3D export."""
    widgets: List[str] = []
    seen: set = set()
    pat = re.compile(
        r'Begin\s+Object\s+Class=/Script/UMG\.(Button|Slider|CheckBox|ComboBoxString|ComboBoxKey|ProgressBar|SpinBox|EditableText|EditableTextBox|TextBlock|Image|WidgetSwitcher)\b[^\r\n]*Name="([^"]+)"'
    )
    for m in pat.finditer(t3d_text or ""):
        wname = m.group(2).strip()
        if wname and wname.lower() not in seen:
            seen.add(wname.lower())
            widgets.append(wname)
    return widgets


def build_pose_asset_sections(
    pose_names: List[str],
    *,
    component: str = "face",
    export_mode: str = "morph",
) -> List[IniSection]:
    """Generate clean [Morph*] or [Parameter*]+[AnimVar*] sections from UPoseAsset pose names."""
    out: List[IniSection] = []
    comp = (component or "face").strip().lower()
    mode = (export_mode or "morph").strip().lower()
    seen: set = set()
    used_slugs: set = set()
    for raw_name in pose_names:
        pname = str(raw_name).strip()
        if not pname or pname.lower() in seen:
            continue
        seen.add(pname.lower())
        base_sid = slugify(pname, "Pose")
        sid = base_sid
        n = 2
        while sid.lower() in used_slugs:
            sid = f"{base_sid}_{n}"
            n += 1
        used_slugs.add(sid.lower())
        if mode == "animvar":
            var_name = f"$pose_{sid.lower()}"
            psec = IniSection(name=f"ParameterPose{sid}", leading_comments=[MANAGED_TAG_UE])
            psec.set("variable", var_name)
            psec.set("type", "float")
            psec.set("default", "0.0")
            psec.set("min", "0.0")
            psec.set("max", "1.0")
            psec.set("label", pname)
            psec.set("public", "true")
            psec.set("persist", "true")
            out.append(psec)

            avsec = IniSection(name=f"AnimVarPose{sid}", leading_comments=[MANAGED_TAG_UE])
            if comp in ("face", "head", "hair"):
                avsec.set("component", "face" if comp == "head" else comp)
            avsec.set("property", pname)
            avsec.set("value", var_name)
            avsec.set("when", 'target.source != "cutscene"')
            out.append(avsec)
        else:
            msec = IniSection(name=f"MorphPose{sid}", leading_comments=[MANAGED_TAG_UE])
            if comp in ("face", "head", "hair"):
                msec.set("component", "face" if comp == "head" else comp)
            msec.set("channel", pname)
            msec.set("label", pname)
            msec.set("min", "0.0")
            msec.set("max", "1.0")
            msec.set("default", "0.0")
            out.append(msec)
    return out


def bind_selected_animation() -> bool:
    """Bind selected AnimSequence or AnimMontage into [Animation*] with auto-detected Slot, Section & Face target."""
    if unreal is None:
        return False
    sel = unreal.EditorUtilityLibrary.get_selected_assets()
    anim = next((a for a in sel if isinstance(a, (unreal.AnimSequence, unreal.AnimMontage))), None)
    if anim is None:
        session.show_dialog_message("SPF 动画绑定", "请先在 Content Browser 选中一个 AnimSequence 或 AnimMontage。", is_error=True)
        return False

    asset_path = normalize_ue_path(anim.get_path_name())
    detected_slot = "DefaultSlot"
    detected_sections: List[str] = []
    if isinstance(anim, unreal.AnimMontage):
        # 1) Read real Montage Sections via UFUNCTION(BlueprintPure) GetNumSections / GetSectionName
        try:
            n_sec = int(anim.get_num_sections())
            for si in range(n_sec):
                sn = str(anim.get_section_name(si)).strip()
                if sn and sn.lower() != "none" and sn not in detected_sections:
                    detected_sections.append(sn)
        except Exception:
            pass
        # 2) Read real Slot name (try exact C++ property name first, then T3D export fallback)
        slot_found = False
        for prop_name in ("SlotAnimTracks", "slot_anim_tracks"):
            try:
                tracks = anim.get_editor_property(prop_name)
                if tracks and len(tracks) > 0:
                    cand = str(tracks[0].get_editor_property("SlotName")).strip()
                    if cand and cand.lower() != "none":
                        detected_slot = cand
                        slot_found = True
                        break
            except Exception:
                pass
        if not slot_found:
            t3d_slots = parse_t3d_montage_slots(_export_asset_t3d_text(anim))
            if t3d_slots:
                detected_slot = t3d_slots[0]

    auto_target = detect_component_target_from_path(anim.get_name(), asset_path)
    target_enum = dialogs.SpfComponentTargetEnum.BODY
    if auto_target == "face":
        target_enum = dialogs.SpfComponentTargetEnum.FACE
    elif auto_target == "hair":
        target_enum = dialogs.SpfComponentTargetEnum.HAIR

    dlg = dialogs.SpfAnimationDialog()
    aid_default = slugify(anim.get_name(), "Anim")
    dlg.set_editor_property("anim_id", aid_default)
    dlg.set_editor_property("label", anim.get_name())
    dlg.set_editor_property("target_component", target_enum)
    dlg.set_editor_property("slot_name", detected_slot)
    dlg.set_editor_property(
        "discovered_sections",
        ", ".join(detected_sections) if detected_sections else "（仅 AnimMontage 包含分段；AnimSequence 留空即可）",
    )
    dlg.set_editor_property("section_name", detected_sections[0] if len(detected_sections) > 1 else "")
    dlg.set_editor_property("play_mode", dialogs.SpfAnimPlayModeEnum.FULL)
    dlg.set_editor_property("hotkey", "None")
    dlg.set_editor_property("modifier", dialogs.SpfKeyModifierEnum.NONE)
    dlg.set_editor_property("stop_on_release", False)
    dlg.set_editor_property("sync_anim", "")
    dlg.set_editor_property("when_expr", "")
    dlg.set_editor_property("loop", auto_target == "face")
    dlg.set_editor_property("rate", 1.0)
    dlg.set_editor_property("blend_in", 0.2)
    dlg.set_editor_property("blend_out", 0.2)
    dlg.set_editor_property("allow_in_cutscene", False)

    if not dialogs._show_details(f"绑定 SPF 动画/表情 [{anim.get_name()}]", dlg):
        return False

    sec = build_animation_section(
        dlg.get_editor_property("anim_id") or aid_default,
        dlg.get_editor_property("label"),
        asset_path,
        component=dialogs.enum_to_ini(dlg.get_editor_property("target_component"), dialogs.COMPONENT_TARGET_MAP, "body"),
        play_mode=dialogs.enum_to_ini(dlg.get_editor_property("play_mode"), dialogs.ANIM_MODE_MAP, "full"),
        slot_name=dlg.get_editor_property("slot_name"),
        section_name=dlg.get_editor_property("section_name"),
        hotkey=dlg.get_editor_property("hotkey"),
        modifier=dialogs.enum_to_ini(dlg.get_editor_property("modifier"), dialogs.KEY_MODIFIER_MAP, "None"),
        stop_on_release=bool(dlg.get_editor_property("stop_on_release")),
        sync_anim=dlg.get_editor_property("sync_anim"),
        when_expr=dlg.get_editor_property("when_expr"),
        loop=bool(dlg.get_editor_property("loop")),
        rate=float(dlg.get_editor_property("rate")),
        blend_in=float(dlg.get_editor_property("blend_in")),
        blend_out=float(dlg.get_editor_property("blend_out")),
        allow_in_cutscene=bool(dlg.get_editor_property("allow_in_cutscene")),
    )

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, aid_default)
    doc.upsert_section(sec)
    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message("SPF 动画/表情绑定完成", f"已写入 [{sec.name}] 到 {saved}\n\n校验结果: {vmsg}", is_error=not ok)
    return ok


def bind_selected_pose_asset() -> bool:
    """Inspect a selected UPoseAsset and generate [Morph*] or [AnimVar*] sliders (defaults to component=face)."""
    if unreal is None:
        return False
    poses = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.PoseAsset)
    if not poses:
        session.show_dialog_message("SPF PoseAsset 扫描", "请先在 Content Browser 选中一个 PoseAsset（例如 *_EditFace_PoseAsset）。", is_error=True)
        return False

    pa = poses[0]
    pose_names: List[str] = []
    try:
        for pn in pa.get_pose_names():
            s = str(pn).strip()
            if s and s not in pose_names:
                pose_names.append(s)
    except Exception:
        pass
    if not pose_names:
        session.show_dialog_message("SPF PoseAsset 扫描", f"未能从 {pa.get_name()} 读取到 Pose 通道名称。", is_error=True)
        return False

    dlg = dialogs.SpfPoseAssetDialog()
    dlg.set_editor_property("discovered_poses", ", ".join(pose_names))
    dlg.set_editor_property("target_component", dialogs.SpfComponentTargetEnum.FACE)
    dlg.set_editor_property("export_mode", dialogs.SpfPoseExportModeEnum.MORPH)
    dlg.set_editor_property("selected_poses", "")

    if not dialogs._show_details(f"扫描表情 PoseAsset [{pa.get_name()}] ({len(pose_names)} 通道)", dlg):
        return False

    filter_raw = dlg.get_editor_property("selected_poses").strip()
    if filter_raw:
        wanted = [t.strip() for t in filter_raw.split(",") if t.strip()]
        chosen = [p for p in pose_names if any(p.lower() == w.lower() for w in wanted)] or wanted
    else:
        chosen = list(pose_names)

    comp = dialogs.enum_to_ini(dlg.get_editor_property("target_component"), dialogs.COMPONENT_TARGET_MAP, "face")
    mode = dialogs.enum_to_ini(dlg.get_editor_property("export_mode"), dialogs.POSE_EXPORT_MODE_MAP, "morph")
    sections = build_pose_asset_sections(chosen, component=comp, export_mode=mode)

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, pa.get_name())
    for sec in sections:
        doc.upsert_section(sec)
    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF PoseAsset 导出完成",
        f"已从 {pa.get_name()} 生成 {len(sections)} 个配置段 (component={comp}, mode={mode}) 并写入:\n{saved}\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def _discover_spf_anim_vars(anim_bp) -> List[Tuple[str, bool]]:
    """Inspect an AnimBlueprint for real PascalCase `Spf*` Float/Vector Blueprint variables via T3D."""
    return parse_t3d_spf_vars(_export_asset_t3d_text(anim_bp))


def bind_selected_physics() -> bool:
    """Bind selected AnimBlueprint into [Physics*] and optionally auto-generate [AnimVar*] for Spf* properties."""
    if unreal is None:
        return False
    bps = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.AnimBlueprint)
    if not bps:
        session.show_dialog_message("SPF 后处理物理绑定", "请先在 Content Browser 选中一个 AnimBlueprint (PPABP)。", is_error=True)
        return False

    bp = bps[0]
    pkg_path = normalize_ue_path(bp.get_path_name())
    bp_class_path = f"{pkg_path}.{bp.get_name()}_C"
    spf_vars = _discover_spf_anim_vars(bp)
    var_summary = ", ".join(f"{n}({'Vec3' if is_v else 'Float'})" for n, is_v in spf_vars) or "未发现公开 Spf* 变量"

    dlg = dialogs.SpfPhysicsDialog()
    pid_default = slugify(bp.get_name(), "Phys")
    dlg.set_editor_property("physics_id", pid_default)
    dlg.set_editor_property("phase", dialogs.SpfPhysicsPhaseEnum.POST)
    dlg.set_editor_property("priority", 10)
    dlg.set_editor_property("link_tag", "")
    dlg.set_editor_property("when_expr", '!game.in_cutscene && target.source != "cutscene"')
    dlg.set_editor_property("allow_when_disabled", True)
    dlg.set_editor_property("reset_on_teleport", True)
    dlg.set_editor_property("discovered_spf_vars", var_summary)
    dlg.set_editor_property("generate_anim_vars", bool(spf_vars))

    if not dialogs._show_details(f"绑定 SPF 物理蓝图 [{bp.get_name()}]", dlg):
        return False

    pid = slugify(dlg.get_editor_property("physics_id"), pid_default)
    # Guard against [PhysicsProfile*] prefix collision in SPF INI compiler
    if pid.lower().startswith("profile"):
        pid = f"Layer{pid}"
    sec = IniSection(name=f"Physics{pid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("ppabp", bp_class_path)
    sec.set("phase", dialogs.enum_to_ini(dlg.get_editor_property("phase"), dialogs.PHYSICS_PHASE_MAP, "post"))
    prio = int(dlg.get_editor_property("priority"))
    if prio != 0:
        sec.set("priority", str(prio))
    ltag = dlg.get_editor_property("link_tag").strip()
    if ltag:
        sec.set("link_tag", ltag)
    when = dlg.get_editor_property("when_expr").strip()
    if when:
        sec.set("when", when)
    sec.set("allow_when_disabled", "true" if dlg.get_editor_property("allow_when_disabled") else "false")
    sec.set("reset_on_teleport", "true" if dlg.get_editor_property("reset_on_teleport") else "false")

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, pid)
    doc.upsert_section(sec)

    av_added = 0
    if dlg.get_editor_property("generate_anim_vars") and spf_vars:
        for vname, is_vec in spf_vars:
            av_sec = IniSection(name=f"AnimVar{slugify(vname)}", leading_comments=[MANAGED_TAG_UE])
            av_sec.set("property", vname)
            if is_vec:
                av_sec.set("vector", "0, 0, 0")
            else:
                av_sec.set("value", "0.0")
            av_sec.set("when", 'target.source != "cutscene" && target.source != "ui"')
            doc.upsert_section(av_sec)
            av_added += 1

    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF 物理蓝图绑定完成",
        f"已写入 [{sec.name}]（附带 {av_added} 条 [AnimVar*]）到 {saved}\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def bind_selected_material_override() -> bool:
    """Inspect real UE shader parameter names on selected MaterialInterface or SkeletalMesh and write [MaterialOverride*]."""
    if unreal is None:
        return False
    sel = unreal.EditorUtilityLibrary.get_selected_assets()
    if not sel:
        session.show_dialog_message("SPF 材质参数覆写", "请先在 Content Browser 选中 MaterialInstance 或 SkeletalMesh。", is_error=True)
        return False

    asset = sel[0]
    mats: List[Tuple[int, object]] = []
    if isinstance(asset, unreal.MaterialInterface):
        mats.append((0, asset))
    elif isinstance(asset, unreal.SkeletalMesh):
        for i, sm in enumerate(asset.get_editor_property("materials")):
            mi = sm.get_editor_property("material_interface")
            if mi:
                mats.append((i, mi))
    else:
        session.show_dialog_message("SPF 材质参数覆写", "请选中 Material / MaterialInstance / SkeletalMesh。", is_error=True)
        return False

    summary_lines: List[str] = []
    for slot_i, mi in mats[:6]:
        try:
            sc = [str(n) for n in unreal.MaterialEditingLibrary.get_scalar_parameter_names(mi)][:10]
            vc = [str(n) for n in unreal.MaterialEditingLibrary.get_vector_parameter_names(mi)][:6]
            tx = [str(n) for n in unreal.MaterialEditingLibrary.get_texture_parameter_names(mi)][:6]
            summary_lines.append(
                f"Slot {slot_i} ({mi.get_name()}): Scalar=[{', '.join(sc)}] | Vector=[{', '.join(vc)}] | Tex=[{', '.join(tx)}]"
            )
        except Exception:
            summary_lines.append(f"Slot {slot_i} ({mi.get_name()})")

    dlg = dialogs.SpfMaterialOverrideDialog()
    dlg.set_editor_property("discovered_params", " || ".join(summary_lines))
    dlg.set_editor_property("override_id", slugify(asset.get_name(), "Mat"))
    dlg.set_editor_property("slot_index", mats[0][0] if mats else 0)
    dlg.set_editor_property("when_expr", "true")
    dlg.set_editor_property("enable_opacity", False)
    dlg.set_editor_property("opacity_expr", "0.5")
    dlg.set_editor_property("opacity_mode", dialogs.SpfOpacityModeEnum.TRANSLUCENT)
    dlg.set_editor_property("scalar_overrides", "")
    dlg.set_editor_property("vector_overrides", "")

    if not dialogs._show_details(f"配置 SPF 实时材质覆写 [{asset.get_name()}]", dlg):
        return False

    oid = slugify(dlg.get_editor_property("override_id"), "Mat")
    sec = IniSection(name=f"MaterialOverride{oid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("slot", str(max(0, int(dlg.get_editor_property("slot_index")))))
    when = dlg.get_editor_property("when_expr").strip()
    if when and when.lower() != "true":
        sec.set("when", when)
    if dlg.get_editor_property("enable_opacity"):
        sec.set("opacity", dlg.get_editor_property("opacity_expr").strip() or "0.5")
        sec.set(
            "opacity_mode",
            dialogs.enum_to_ini(dlg.get_editor_property("opacity_mode"), dialogs.OPACITY_MODE_MAP, "translucent"),
        )

    for tok in dlg.get_editor_property("scalar_overrides").split(","):
        if "=" in tok:
            pn, pv = tok.split("=", 1)
            if pn.strip() and pv.strip():
                sec.set(f"scalar.{pn.strip()}", pv.strip())

    for tok in dlg.get_editor_property("vector_overrides").split(";"):
        if "=" in tok:
            pn, pv = tok.split("=", 1)
            if pn.strip() and pv.strip():
                sec.set(f"vector.{pn.strip()}", pv.strip())

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, oid)
    doc.upsert_section(sec)

    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message("SPF 材质覆写已保存", f"已写入 [{sec.name}] 到 {saved}\n\n校验结果: {vmsg}", is_error=not ok)
    return ok


def bind_selected_mpc() -> bool:
    """Inspect real parameters on a selected MaterialParameterCollection and write [MPC*]."""
    if unreal is None:
        return False
    mpcs = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.MaterialParameterCollection)
    if not mpcs:
        session.show_dialog_message("SPF MPC 绑定", "请先在 Content Browser 选中一个 MaterialParameterCollection (MPC)。", is_error=True)
        return False

    mpc = mpcs[0]
    asset_path = normalize_ue_path(mpc.get_path_name())
    mid = slugify(mpc.get_name(), "Mpc")
    sec = IniSection(name=f"MPC{mid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("asset", asset_path)
    sec.set("priority", "10")

    scalars = [str(n) for n in mpc.get_scalar_parameter_names()]
    vectors = [str(n) for n in mpc.get_vector_parameter_names()]
    for sn in scalars:
        raw_sv = mpc.get_scalar_parameter_default_value(unreal.Name(sn))
        dv = raw_sv[0] if isinstance(raw_sv, tuple) else raw_sv
        sec.set(f"scalar.{sn}", fmt_float(float(dv), 3))
    for vn in vectors:
        raw_vv = mpc.get_vector_parameter_default_value(unreal.Name(vn))
        dv = raw_vv[0] if isinstance(raw_vv, tuple) else raw_vv
        sec.set(f"vector.{vn}", f"{fmt_float(dv.r, 3)}, {fmt_float(dv.g, 3)}, {fmt_float(dv.b, 3)}, {fmt_float(dv.a, 3)}")

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, mid)
    doc.upsert_section(sec)
    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF MPC 已导出",
        f"已自动读取 {len(scalars)} 个 Scalar 与 {len(vectors)} 个 Vector 参数并写入 [{sec.name}]。\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def bind_selected_widget_blueprint() -> bool:
    """Inspect selected UMG WidgetBlueprint CDO properties and write [UIWidget*] with bind.* helpers."""
    if unreal is None:
        return False
    wbps = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.WidgetBlueprint)
    if not wbps:
        session.show_dialog_message("SPF UMG 绑定", "请先在 Content Browser 选中一个 WidgetBlueprint (WBP_*)。", is_error=True)
        return False

    wbp = wbps[0]
    pkg_path = normalize_ue_path(wbp.get_path_name())
    cls_path = f"{pkg_path}.{wbp.get_name()}_C"

    discovered = parse_t3d_umg_widgets(_export_asset_t3d_text(wbp))

    dlg = dialogs.SpfUiWidgetDialog()
    wid_default = slugify(wbp.get_name(), "Widget")
    dlg.set_editor_property("widget_id", wid_default)
    dlg.set_editor_property("mode", dialogs.SpfUiWidgetModeEnum.OVERLAY)
    dlg.set_editor_property("z_order", 99995)
    dlg.set_editor_property("input_mode", dialogs.SpfUiInputModeEnum.CURSOR)
    dlg.set_editor_property("hotkey", "Slash")
    dlg.set_editor_property("modifier", dialogs.SpfKeyModifierEnum.NONE)
    dlg.set_editor_property("visible_expr", "!game.in_cutscene")
    dlg.set_editor_property("discovered_controls", ", ".join(discovered[:20]) or "（按钮交互建议在蓝图事件中调用 BFL_SpfApi）")
    dlg.set_editor_property("auto_bind_lines", "")

    if not dialogs._show_details(f"配置 SPF 自定义 UMG [{wbp.get_name()}]", dlg):
        return False

    wid = slugify(dlg.get_editor_property("widget_id"), wid_default)
    mode = dialogs.enum_to_ini(dlg.get_editor_property("mode"), dialogs.UI_WIDGET_MODE_MAP, "overlay")
    sec = IniSection(name=f"UIWidget{wid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("widget", cls_path)
    sec.set("mode", mode)
    if mode == "overlay":
        sec.set("z_order", str(int(dlg.get_editor_property("z_order"))))
    sec.set("input", dialogs.enum_to_ini(dlg.get_editor_property("input_mode"), dialogs.UI_INPUT_MODE_MAP, "cursor"))
    hk = dlg.get_editor_property("hotkey").strip()
    if hk and hk.lower() != "none":
        sec.set("key", hk)
        mk = dialogs.enum_to_ini(dlg.get_editor_property("modifier"), dialogs.KEY_MODIFIER_MAP, "None")
        if mk and mk != "None":
            sec.set("modifier", mk)
    vis = dlg.get_editor_property("visible_expr").strip()
    if vis:
        sec.set("visible", vis)

    for tok in dlg.get_editor_property("auto_bind_lines").split(";"):
        if "=" in tok:
            wn, cmd = tok.split("=", 1)
            if wn.strip() and cmd.strip():
                sec.set(f"bind.{wn.strip()}", cmd.strip())

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    ensure_mod_header(doc, wid)
    doc.upsert_section(sec)
    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF UMG 已绑定",
        f"已写入 [{sec.name}] 到 {saved}\n提示：按钮点击推荐使用 /Game/SPF/Core/BFL_SpfApi。\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def audit_mod_ini_against_ue_assets(silent: bool = False) -> Tuple[bool, str]:
    """Full Pre-Cook Audit: cross-check every path, slot, and MorphTarget in mod.ini against REAL UE 5.4 assets."""
    st = session.load_session()
    if not st.mod_ini_path:
        msg = "尚未配置活动 mod.ini 路径"
        if not silent:
            session.show_dialog_message("SPF 全量校验", msg, is_error=True)
        return False, msg

    doc = load_ini_file(st.mod_ini_path)
    errors: List[str] = []
    warns: List[str] = []

    val_ok, val_msg = validate_mod_ini(st.mod_ini_path, st.spf_validate_exe)
    if not val_ok:
        errors.append(f"spf_validate 失败: {val_msg}")

    if unreal is not None:
        def _asset_exists(ue_path: str) -> bool:
            p = normalize_ue_path(ue_path)
            if p.endswith("_C") and "." in p:
                p = p.rsplit(".", 1)[0]
            return bool(p and unreal.EditorAssetLibrary.does_asset_exist(p))

        loaded_meshes = []
        for tsec in doc.find_sections_by_prefix("Target"):
            for tok in tsec.get_multiline_joined("meshes", ",").split(","):
                p = normalize_ue_path(tok)
                if not p:
                    continue
                if not _asset_exists(p):
                    warns.append(f"[{tsec.name}] 目标网格不在当前工程中（若为游戏原版路径可忽略）: {p}")
                else:
                    sk = unreal.EditorAssetLibrary.load_asset(p)
                    if isinstance(sk, unreal.SkeletalMesh):
                        loaded_meshes.append(sk)

        max_slots = max((len(sk.get_editor_property("materials")) for sk in loaded_meshes), default=0)
        valid_morphs = set()
        for sk in loaded_meshes:
            try:
                for mn in sk.get_all_morph_target_names():
                    valid_morphs.add(str(mn))
            except Exception:
                pass

        if max_slots > 0:
            for g in doc.find_sections_by_prefix("ToggleGroup"):
                for tok in g.get("managed", "").split(","):
                    if tok.strip().isdigit() and int(tok.strip()) >= max_slots:
                        errors.append(f"[{g.name}] managed 槽位 {tok.strip()} 越界（网格共 {max_slots} 槽）")
            for mo in doc.find_sections_by_prefix("MaterialOverride"):
                sl = mo.get("slot", "").strip()
                if sl.isdigit() and int(sl) >= max_slots:
                    errors.append(f"[{mo.name}] slot={sl} 越界（网格共 {max_slots} 槽）")

        if valid_morphs:
            for m in doc.find_sections_by_prefix("Morph"):
                comp = m.get("component", "").strip().lower()
                if comp in ("face", "head", "hair"):
                    continue
                ch = m.get("channel", "").strip()
                if ch and ch not in valid_morphs:
                    warns.append(f"[{m.name}] channel='{ch}' 未在当前 UE SkeletalMesh 的 MorphTargets 中找到")

        for sec in doc.sections:
            sl = sec.name.lower()
            for key in ("ppabp", "asset", "mesh", "static_mesh", "niagara", "loop_anim", "widget"):
                if sl.startswith(("physics", "animation", "attach", "uiwidget", "mpc")):
                    p = normalize_ue_path(sec.get(key, ""))
                    if p and not _asset_exists(p):
                        warns.append(f"[{sec.name}] {key} 未在当前工程找到: {p}")

    lines = [f"mod.ini: {st.mod_ini_path}", f"编译器校验: {val_msg}"]
    if errors:
        lines.append("\n[错误]")
        lines.extend(f"- {e}" for e in errors)
    if warns:
        lines.append("\n[提醒]")
        lines.extend(f"- {w}" for w in warns)
    if not errors and not warns:
        lines.append("\n全部资产路径、槽位与形态键校验通过！")

    report = "\n".join(lines)
    if not silent:
        session.show_dialog_message("SPF 烹制前全量校验报告", report, is_error=bool(errors))
    return (len(errors) == 0), report


def hot_sync_mod_ini_to_aurora() -> bool:
    """Run full pre-cook audit and copy active mod.ini straight into AuroraMods/<subdir>/mod.ini for instant F10 reload."""
    st = session.load_session()
    ok, report = audit_mod_ini_against_ue_assets(silent=True)
    if not ok:
        session.show_dialog_message("SPF 热同步已阻止", f"校验未通过，未覆盖游戏目录：\n\n{report}", is_error=True)
        return False

    doc = load_ini_file(st.mod_ini_path)
    mod_sec = doc.find_section("Mod")
    subdir = st.aurora_mod_subdir or (mod_sec.get("id") if mod_sec else "")
    d_ok, d_msg = hot_deploy_mod_ini(st.mod_ini_path, st.aurora_mods_dir, subdir)
    session.show_dialog_message(
        "SPF 校验并热同步完成" if d_ok else "SPF 热同步失败",
        f"已推送到游戏目录（运行中游戏自动 F10 热重载）：\n{d_msg}\n\n{report}" if d_ok else d_msg,
        is_error=not d_ok,
    )
    return d_ok
