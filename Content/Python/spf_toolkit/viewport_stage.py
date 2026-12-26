"""UE 5.4 Level Viewport WYSIWYG Attachment Stage for SpfToolkit.

Spawns tagged temporary actors (`SPF_PREVIEW_STAGE`) directly in the UE 5.4 Editor Viewport:
  - Hero `SkeletalMeshActor`: character reference under real UE lighting
  - Attached `NiagaraActor` / `StaticMeshActor` / `SkeletalMeshActor`: drag with UE native W/E/R
    in real UE lighting & VFX, then 1-click capture exact cm `offset=` into `mod.ini`
  - Read-only `TriggerSphere` / `TriggerCapsule` visualization for Blender-authored `[Interact*]`
    zones so attachment placement can see hitbox boundaries without overwriting Blender sections
"""

from __future__ import annotations

from typing import Optional, Tuple

from . import asset_tools, dialogs, session
from .spf_ini_io import (
    MANAGED_TAG_UE,
    IniDocument,
    IniSection,
    fmt_float,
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

STAGE_TAG = "SPF_PREVIEW_STAGE"
HERO_TAG = "SPF_STAGE_HERO"
ATTACH_TAG_PREFIX = "SPF_STAGE_ATTACH:"
BONE_TAG_PREFIX = "SPF_STAGE_BONE:"


def _actor_subsys():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _get_tag_value(actor, prefix: str) -> str:
    for t in actor.get_editor_property("tags"):
        s = str(t)
        if s.startswith(prefix):
            return s[len(prefix) :]
    return ""


def _has_tag(actor, tag: str) -> bool:
    return any(str(t) == tag for t in actor.get_editor_property("tags"))


def find_stage_hero():
    if unreal is None:
        return None
    for actor in _actor_subsys().get_all_level_actors():
        if _has_tag(actor, HERO_TAG):
            return actor
    return None


def clear_stage(silent: bool = False) -> int:
    if unreal is None:
        return 0
    subsys = _actor_subsys()
    removed = 0
    for actor in list(subsys.get_all_level_actors()):
        if _has_tag(actor, STAGE_TAG):
            subsys.destroy_actor(actor)
            removed += 1
    if not silent:
        session.log_info(f"已清理 UE 视口预览舞台（移除 {removed} 个临时 Actor）")
    return removed


def _parse_offset_9(raw: str) -> Tuple[float, float, float, float, float, float, float, float, float]:
    vals = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    for i, tok in enumerate(parts[:9]):
        try:
            vals[i] = float(tok)
        except ValueError:
            pass
    return tuple(vals)  # type: ignore


def _parse_offset_3(raw: str) -> Tuple[float, float, float]:
    vals = [0.0, 0.0, 0.0]
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    for i, tok in enumerate(parts[:3]):
        try:
            vals[i] = float(tok)
        except ValueError:
            pass
    return (vals[0], vals[1], vals[2])


def _spawn_attach_actor_on_hero(hero, sec: IniSection):
    subsys = _actor_subsys()
    skel_comp = hero.skeletal_mesh_component
    aid = sec.name[len("Attach") :] or sec.name
    mount_bone = sec.get("mount_bone", "").strip()
    ox, oy, oz, pitch, yaw, roll, sx, sy, sz = _parse_offset_9(sec.get("offset", ""))

    niagara_path = normalize_ue_path(sec.get("niagara", ""))
    sm_path = normalize_ue_path(sec.get("static_mesh", ""))
    sk_path = normalize_ue_path(sec.get("mesh", ""))

    niagara_actor_cls = getattr(unreal, "NiagaraActor", None)
    actor = None
    if niagara_path and niagara_actor_cls is not None and unreal.EditorAssetLibrary.does_asset_exist(niagara_path):
        asset = unreal.EditorAssetLibrary.load_asset(niagara_path)
        actor = subsys.spawn_actor_from_class(niagara_actor_cls, unreal.Vector(0, 0, 0))
        if actor and asset:
            actor.niagara_component.set_asset(asset)
    elif sm_path and unreal.EditorAssetLibrary.does_asset_exist(sm_path):
        asset = unreal.EditorAssetLibrary.load_asset(sm_path)
        actor = subsys.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
        if actor and asset:
            actor.static_mesh_component.set_static_mesh(asset)
    elif sk_path and unreal.EditorAssetLibrary.does_asset_exist(sk_path):
        asset = unreal.EditorAssetLibrary.load_asset(sk_path)
        actor = subsys.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0))
        if actor and asset:
            actor.skeletal_mesh_component.set_skeletal_mesh_asset(asset)
    else:
        actor = subsys.spawn_actor_from_class(unreal.TriggerSphere, unreal.Vector(0, 0, 0))
        if actor and actor.root_component:
            try:
                actor.root_component.set_sphere_radius(6.0, False)
            except Exception:
                pass

    if not actor:
        return None

    actor.set_actor_label(f"[SPF Attach] {aid} ({mount_bone or 'Root'})")
    tags = [
        unreal.Name(STAGE_TAG),
        unreal.Name(f"{ATTACH_TAG_PREFIX}{sec.name}"),
        unreal.Name(f"{BONE_TAG_PREFIX}{mount_bone}"),
    ]
    actor.set_editor_property("tags", tags)

    socket_name = unreal.Name(mount_bone) if mount_bone else unreal.Name("None")
    try:
        actor.attach_to_component(
            skel_comp,
            socket_name,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            False,
        )
    except Exception:
        actor.attach_to_actor(
            hero,
            socket_name,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            False,
        )

    root = actor.root_component
    if root:
        root.set_relative_location(unreal.Vector(ox, oy, oz), False, False)
        root.set_relative_rotation(unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), False, False)
        root.set_relative_scale3d(unreal.Vector(sx, sy, sz))
    return actor


def _spawn_interact_reference_on_hero(hero, sec: IniSection):
    """Read-only spatial reference of Blender-authored [Interact*] hitboxes (never written back by UE)."""
    subsys = _actor_subsys()
    skel_comp = hero.skeletal_mesh_component
    iid = sec.name[len("Interact") :] or sec.name
    bone = sec.get("bone", "").strip()
    bone_b = sec.get("bone_b", "").strip()
    ox, oy, oz = _parse_offset_3(sec.get("offset", ""))
    radius = max(0.5, sec.get_float("radius", 6.5))

    is_capsule = bool(bone_b)
    actor_cls = unreal.TriggerCapsule if is_capsule else unreal.TriggerSphere
    actor = subsys.spawn_actor_from_class(actor_cls, unreal.Vector(0, 0, 0))
    if not actor:
        return None

    actor.set_actor_label(f"[SPF Interact Ref] {iid} ({bone}{'->' + bone_b if bone_b else ''})")
    actor.set_editor_property("tags", [unreal.Name(STAGE_TAG)])

    socket_name = unreal.Name(bone) if bone else unreal.Name("None")
    try:
        actor.attach_to_component(
            skel_comp,
            socket_name,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            unreal.AttachmentRule.KEEP_RELATIVE,
            False,
        )
    except Exception:
        pass

    root = actor.root_component
    if root:
        if is_capsule:
            half_h = max(radius, 25.0)
            try:
                idx_a = skel_comp.get_bone_index(unreal.Name(bone))
                idx_b = skel_comp.get_bone_index(unreal.Name(bone_b))
                if idx_a >= 0 and idx_b >= 0:
                    tf_a = skel_comp.get_bone_transform(unreal.Name(bone), unreal.RelativeTransformSpace.RTS_WORLD)
                    tf_b = skel_comp.get_bone_transform(unreal.Name(bone_b), unreal.RelativeTransformSpace.RTS_WORLD)
                    dist = (tf_b.translation - tf_a.translation).length()
                    half_h = max(radius, dist * 0.5 + radius)
            except Exception:
                pass
            try:
                root.set_capsule_size(radius, half_h, False)
            except Exception:
                pass
        else:
            try:
                root.set_sphere_radius(radius, False)
            except Exception:
                pass
        root.set_relative_location(unreal.Vector(ox, oy, oz), False, False)
    return actor


def spawn_or_refresh_stage(mesh_asset_path: Optional[str] = None) -> bool:
    """Spawn a live WYSIWYG UE Viewport attachment stage for the active mod.ini (or selected SkeletalMesh)."""
    if unreal is None:
        return False

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path) if st.mod_ini_path else IniDocument()

    target_path = normalize_ue_path(mesh_asset_path or "")
    if not target_path:
        sel = unreal.EditorUtilityLibrary.get_selected_assets_of_class(unreal.SkeletalMesh)
        if sel:
            target_path = normalize_ue_path(sel[0].get_path_name())
    if not target_path:
        for tsec in doc.find_sections_by_prefix("Target"):
            raw = tsec.get_multiline_joined("meshes", ",")
            for tok in raw.split(","):
                cand = normalize_ue_path(tok)
                if cand and unreal.EditorAssetLibrary.does_asset_exist(cand):
                    target_path = cand
                    break
            if target_path:
                break

    if not target_path or not unreal.EditorAssetLibrary.does_asset_exist(target_path):
        session.show_dialog_message(
            "SPF 挂件舞台",
            "请先在 Content Browser 中选中一个 SkeletalMesh，或先在 mod.ini 的 [Target*] 中配置有效的 /Game/... 网格路径。",
            is_error=True,
        )
        return False

    clear_stage(silent=True)
    sk_asset = unreal.EditorAssetLibrary.load_asset(target_path)
    subsys = _actor_subsys()
    hero = subsys.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if not hero:
        session.show_dialog_message("SPF 挂件舞台", "生成 SkeletalMeshActor 失败", is_error=True)
        return False

    hero.skeletal_mesh_component.set_skeletal_mesh_asset(sk_asset)
    hero.set_actor_label(f"[SPF Hero] {sk_asset.get_name()}")
    hero.set_editor_property("tags", [unreal.Name(STAGE_TAG), unreal.Name(HERO_TAG)])

    attach_cnt = 0
    for asec in doc.find_sections_by_prefix("Attach"):
        if _spawn_attach_actor_on_hero(hero, asec) is not None:
            attach_cnt += 1

    interact_cnt = 0
    for isec in doc.find_sections_by_prefix("Interact"):
        if _spawn_interact_reference_on_hero(hero, isec) is not None:
            interact_cnt += 1

    subsys.set_selected_level_actors([hero])
    session.log_info(
        f"已启动 SPF 视口挂件舞台：{sk_asset.get_name()} | 挂件×{attach_cnt} | 热区参考×{interact_cnt}。"
        " 用 W/E/R 摆好挂件后，点菜单「SPF → 捕获视口挂件变换写入 mod.ini」即可精准同步！"
    )
    return True


def mount_selected_asset_on_stage() -> bool:
    """Mount the Content Browser selected NiagaraSystem / StaticMesh / SkeletalMesh onto the stage hero."""
    if unreal is None:
        return False
    sel = unreal.EditorUtilityLibrary.get_selected_assets()
    if not sel:
        session.show_dialog_message("SPF 挂件预览", "请先在 Content Browser 中选中一个 NiagaraSystem、StaticMesh 或 SkeletalMesh。", is_error=True)
        return False

    asset = sel[0]
    asset_path = normalize_ue_path(asset.get_path_name())
    niagara_sys_cls = getattr(unreal, "NiagaraSystem", None)
    kind = ""
    if niagara_sys_cls is not None and isinstance(asset, niagara_sys_cls):
        kind = "niagara"
    elif isinstance(asset, unreal.StaticMesh):
        kind = "static_mesh"
    elif isinstance(asset, unreal.SkeletalMesh):
        kind = "mesh"
    else:
        session.show_dialog_message("SPF 挂件预览", f"不支持作为 [Attach*] 的资产类型: {type(asset).__name__}", is_error=True)
        return False

    dlg = dialogs.SpfAttachDialog()
    default_id = slugify(asset.get_name(), "Attach")
    dlg.set_editor_property("attach_id", default_id)
    dlg.set_editor_property("label", asset.get_name())
    dlg.set_editor_property("mount_bone", "spine_03")
    dlg.set_editor_property("copy_pose", False)
    dlg.set_editor_property("visible_expr", "true")
    dlg.set_editor_property("loop_anim", "")
    dlg.set_editor_property("ppabp", "")
    dlg.set_editor_property("enable_ground_trace", kind == "niagara")
    dlg.set_editor_property("ground_trace_dist", 500.0)
    dlg.set_editor_property("ground_trace_interval", 0.05)
    dlg.set_editor_property("niagara_extra_params", "")

    if not dialogs._show_details(f"配置 SPF 挂件 [{asset.get_name()}]", dlg):
        return False

    aid = slugify(dlg.get_editor_property("attach_id"), default_id)
    bone = dlg.get_editor_property("mount_bone").strip() or "spine_03"
    sec = IniSection(name=f"Attach{aid}", leading_comments=[MANAGED_TAG_UE])
    sec.set("label", dlg.get_editor_property("label").strip() or aid)
    sec.set(kind, asset_path)
    sec.set("mount_bone", bone)
    if kind == "mesh" and dlg.get_editor_property("copy_pose"):
        sec.set("copy_pose", "true")
    sec.set("offset", "0, 0, 0, 0, 0, 0, 1, 1, 1")
    vis = dlg.get_editor_property("visible_expr").strip()
    if vis and vis.lower() != "true":
        sec.set("visible", vis)
    la = normalize_ue_path(dlg.get_editor_property("loop_anim"))
    if la:
        sec.set("loop_anim", la)
    pp = normalize_ue_path(dlg.get_editor_property("ppabp"))
    if pp:
        sec.set("ppabp", pp)

    if kind == "niagara":
        if dlg.get_editor_property("enable_ground_trace"):
            sec.set("niagara.ground_trace", "true")
            sec.set("niagara.ground_trace_dist", fmt_float(dlg.get_editor_property("ground_trace_dist"), 1))
            sec.set("niagara.ground_trace_interval", fmt_float(dlg.get_editor_property("ground_trace_interval"), 3))
        ex_raw = dlg.get_editor_property("niagara_extra_params").strip()
        for tok in ex_raw.split(","):
            if "=" in tok:
                ek, ev = tok.split("=", 1)
                ek = ek.strip()
                if ek and ev.strip():
                    key_full = ek if ek.lower().startswith("niagara.") else f"niagara.{ek}"
                    sec.set(key_full, ev.strip())

    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    asset_tools.ensure_mod_header(doc, aid)
    doc.upsert_section(sec)
    saved = save_ini_file(doc, st.mod_ini_path)

    hero = find_stage_hero()
    if hero is not None:
        subsys = _actor_subsys()
        # Replace any previously spawned stage actor for the exact same [Attach<ID>] so re-mounting never duplicates!
        for existing in list(subsys.get_all_level_actors()):
            if _has_tag(existing, STAGE_TAG) and _get_tag_value(existing, ATTACH_TAG_PREFIX).lower() == sec.name.lower():
                subsys.destroy_actor(existing)
        actor = _spawn_attach_actor_on_hero(hero, sec)
        if actor:
            subsys.set_selected_level_actors([actor])

    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF 挂件已挂载",
        f"已写入 [{sec.name}] 到 {saved}\n"
        f"{'已挂载到视口角色上：直接用 W/E/R 摆位后点「捕获视口挂件变换写入 mod.ini」！' if hero else '提示：启动挂件舞台后可在视口直接用 W/E/R 拖拽摆位。'}\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok


def capture_stage_transforms_to_ini() -> bool:
    """WYSIWYG Capture: read exact UE viewport transforms of all SPF Attach stage actors back to mod.ini."""
    if unreal is None:
        return False
    st = session.load_session()
    doc = load_ini_file(st.mod_ini_path)
    subsys = _actor_subsys()

    att_updated = 0
    for actor in subsys.get_all_level_actors():
        if not _has_tag(actor, STAGE_TAG):
            continue
        root = actor.root_component
        if root is None:
            continue

        attach_sec_name = _get_tag_value(actor, ATTACH_TAG_PREFIX)
        if attach_sec_name:
            sec = doc.find_section(attach_sec_name)
            if sec is not None:
                loc = root.get_editor_property("relative_location")
                rot = root.get_editor_property("relative_rotation")
                scl = root.get_editor_property("relative_scale3d")
                vals = [loc.x, loc.y, loc.z, rot.pitch, rot.yaw, rot.roll, scl.x, scl.y, scl.z]
                sec.set("offset", ", ".join(fmt_float(v, 3) for v in vals))
                att_updated += 1

    saved = save_ini_file(doc, st.mod_ini_path)
    ok, vmsg = validate_mod_ini(saved, st.spf_validate_exe)
    session.show_dialog_message(
        "SPF 视口挂件变换已捕获",
        f"已无损同步到 {saved}：\n- 更新挂件 [Attach*] × {att_updated}\n\n校验结果: {vmsg}",
        is_error=not ok,
    )
    return ok
