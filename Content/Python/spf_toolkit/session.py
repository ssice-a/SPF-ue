"""Persistent per-project workspace session for SpfToolkit (active mod.ini & AuroraMods hot-sync)."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from .spf_ini_io import detect_aurora_mods_dir, find_spf_validate_exe

try:
    import unreal  # type: ignore
except ImportError:
    unreal = None


@dataclass
class SpfSessionState:
    mod_ini_path: str = ""
    aurora_mods_dir: str = ""
    aurora_mod_subdir: str = ""
    spf_validate_exe: str = ""


def _session_file_path() -> Path:
    if unreal is not None:
        try:
            saved_dir = unreal.Paths.project_saved_dir()
            return Path(saved_dir) / "SpfToolkit" / "session.json"
        except Exception:
            pass
    return Path.home() / ".spf_ue_session.json"


def load_session() -> SpfSessionState:
    fp = _session_file_path()
    state = SpfSessionState()
    if fp.is_file():
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            state.mod_ini_path = str(data.get("mod_ini_path", ""))
            state.aurora_mods_dir = str(data.get("aurora_mods_dir", ""))
            state.aurora_mod_subdir = str(data.get("aurora_mod_subdir", ""))
            state.spf_validate_exe = str(data.get("spf_validate_exe", ""))
        except Exception:
            pass
    if not state.aurora_mods_dir:
        state.aurora_mods_dir = detect_aurora_mods_dir()
    if not state.spf_validate_exe:
        state.spf_validate_exe = find_spf_validate_exe()
    if not state.mod_ini_path and unreal is not None:
        try:
            proj_dir = Path(unreal.Paths.project_dir())
            default_ini = proj_dir / "Saved" / "SpfToolkit" / "mod.ini"
            state.mod_ini_path = str(default_ini)
        except Exception:
            pass
    return state


def save_session(state: SpfSessionState) -> str:
    fp = _session_file_path()
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(asdict(state), indent=2, ensure_ascii=False), encoding="utf-8")
    return str(fp)


def log_info(msg: str) -> None:
    if unreal is not None:
        unreal.log(f"[SpfToolkit] {msg}")
    else:
        print(f"[SpfToolkit] {msg}")


def log_warn(msg: str) -> None:
    if unreal is not None:
        unreal.log_warning(f"[SpfToolkit] {msg}")
    else:
        print(f"[SpfToolkit WARN] {msg}")


def log_error(msg: str) -> None:
    if unreal is not None:
        unreal.log_error(f"[SpfToolkit] {msg}")
    else:
        print(f"[SpfToolkit ERROR] {msg}")


def is_interactive_editor() -> bool:
    """Return True only when running inside an interactive UE 5.4 Editor (not commandlet/unattended)."""
    if unreal is None:
        return False
    try:
        if not unreal.is_editor():
            return False
    except Exception:
        return False
    try:
        if unreal.SystemLibrary.is_unattended():
            return False
    except Exception:
        pass
    try:
        cmd = str(unreal.SystemLibrary.get_command_line()).lower()
        if "-run=" in cmd or "-nullrhi" in cmd:
            return False
    except Exception:
        pass
    if any(str(a).lower().startswith("-run=") for a in sys.argv[1:]):
        return False
    return True


def show_dialog_message(title: str, message: str, is_error: bool = False) -> None:
    if is_error:
        log_error(f"{title}: {message}")
    else:
        log_info(f"{title}: {message}")
    if unreal is not None:
        if not is_interactive_editor():
            return
        try:
            unreal.EditorDialog.show_message(
                title,
                message,
                unreal.AppMsgType.OK,
                unreal.AppReturnType.OK,
            )
        except Exception:
            pass
