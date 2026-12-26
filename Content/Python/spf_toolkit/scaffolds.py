"""Advanced UE 5.4 UMG Scaffold: BFL_SpfApi blueprint stub generator."""

from __future__ import annotations

from typing import List, Tuple

from . import session

try:
    import unreal  # type: ignore
except ImportError:
    unreal = None

BFL_PACKAGE_PATH = "/Game/SPF/Core"
BFL_ASSET_NAME = "BFL_SpfApi"

API_SIGNATURES: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("SpfSetParam", [("ModId", "String"), ("VarName", "String"), ("Value", "Float")]),
    ("SpfCycleGroup", [("ModId", "String"), ("GroupId", "String")]),
    ("SpfSetGroupState", [("ModId", "String"), ("GroupId", "String"), ("StateIndex", "Integer")]),
    ("SpfRunAction", [("ModId", "String"), ("ActionId", "String")]),
    ("SpfPlayAnim", [("ModId", "String"), ("AnimId", "String")]),
    ("SpfStopAnim", [("ModId", "String"), ("AnimId", "String")]),
    ("SpfResetMod", [("ModId", "String")]),
    ("SpfSelectMod", [("ModId", "String")]),
    ("SpfSetPanelOpen", [("bOpen", "Boolean")]),
    ("SpfToggleOverlay", [("ModId", "String"), ("WidgetId", "String")]),
    ("SpfSendCommand", [("CommandLine", "String")]),
]


def format_signature_reference() -> str:
    lines: List[str] = []
    for fname, params in API_SIGNATURES:
        sig = ", ".join(f"{p}: {t}" for p, t in params)
        lines.append(f"  - {fname}({sig})")
    return "\n".join(lines)


def generate_spf_api_bp(silent: bool = False) -> bool:
    """Create `/Game/SPF/Core/BFL_SpfApi` with 11 function graph stubs (UE Python API cannot add pins)."""
    if unreal is None:
        return False

    full_path = f"{BFL_PACKAGE_PATH}/{BFL_ASSET_NAME}"
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        bp = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        factory = unreal.BlueprintFunctionLibraryFactory()
        bp = asset_tools.create_asset(BFL_ASSET_NAME, BFL_PACKAGE_PATH, unreal.Blueprint, factory)

    if not bp:
        if not silent:
            session.show_dialog_message("BFL_SpfApi", f"创建 {full_path} 失败", is_error=True)
        return False

    added_funcs: List[str] = []
    for fname, _params in API_SIGNATURES:
        try:
            existing = unreal.BlueprintEditorLibrary.find_graph(bp, unreal.Name(fname))
            if existing is None:
                unreal.BlueprintEditorLibrary.add_function_graph(bp, fname)
                added_funcs.append(fname)
        except Exception as exc:
            session.log_warn(f"add_function_graph({fname}) skipped: {exc}")

    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception:
        pass
    unreal.EditorAssetLibrary.save_asset(full_path)

    sig_table = format_signature_reference()
    msg = (
        f"已创建蓝图骨架: {full_path}\n"
        f"新增空函数图表 ({len(added_funcs)}/{len(API_SIGNATURES)}): {', '.join(added_funcs) or '全部已存在'}\n\n"
        "注意：UE 5.4 Python API 不支持自动创建函数输入引脚，请打开上述函数按以下签名补齐输入引脚（函数体留空即可，由 SPF 运行时自动拦截）：\n"
        f"{sig_table}"
    )
    if not silent:
        session.show_dialog_message("BFL_SpfApi 蓝图骨架已生成", msg)
    else:
        session.log_info(msg)
    return True
