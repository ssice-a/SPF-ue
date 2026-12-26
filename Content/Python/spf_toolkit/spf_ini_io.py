"""Shared lossless SPF v1 mod.ini parser, section-level merger, and validator bridge.

Both SPF-blender and SPF-ue use this exact module so authoring across Blender,
UE 5.4, and manual text edits never overwrites or destroys another tool's sections.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple


BUILTIN_ICONS: Tuple[Tuple[str, str, str], ...] = (
    ("clothes", "服装 / Clothes", "IC_Mod_Clothes.png"),
    ("coat", "外套 / Coat", "IC_Mod_Coat.png"),
    ("sleeves", "袖子 / Sleeves", "IC_Mod_Sleeves.png"),
    ("gloves", "手套 / Gloves", "IC_Mod_Gloves.png"),
    ("dress", "连衣裙 / Dress", "IC_Mod_Dress.png"),
    ("skirt", "裙子 / Skirt", "IC_Mod_Skirt.png"),
    ("front_skirt", "前摆 / Front Skirt", "IC_Mod_FrontSkirt.png"),
    ("coattail", "衣摆 / Coat Tail", "IC_Mod_CoatTail.png"),
    ("shorts", "短裤 / Shorts", "IC_Mod_Shorts.png"),
    ("bra", "内衣 / Bra", "IC_Mod_Bra.png"),
    ("panties", "内裤 / Panties", "IC_Mod_Panties.png"),
    ("stockings", "丝袜 / Stockings", "IC_Mod_Stockings.png"),
    ("shoes", "鞋子 / Shoes", "IC_Mod_Shoes.png"),
    ("collar", "领饰 / Collar", "IC_Mod_Collar.png"),
    ("ribbon", "丝带 / Ribbon", "IC_Mod_Ribbon.png"),
    ("accessory", "饰品 / Accessory", "IC_Mod_Accessory.png"),
    ("hat", "帽子 / Hat", "IC_Mod_Hat.png"),
    ("glasses", "眼镜 / Glasses", "IC_Mod_Glasses.png"),
    ("hair", "头发 / Hair", "IC_Mod_Hair.png"),
    ("weapon", "武器 / Weapon", "IC_Mod_Weapon.png"),
    ("wings", "翅膀 / Wings", "IC_Mod_Wings.png"),
    ("tail", "尾巴 / Tail", "IC_Mod_Tail.png"),
    ("fx", "特效 / FX", "IC_Mod_FX.png"),
    ("chest", "胸部 / Chest", "IC_Mod_Chest.png"),
    ("body", "身体 / Body", "IC_Mod_Body.png"),
    ("morph", "形态键 / Morph", "IC_Mod_Morph.png"),
    ("vagina", "部位 A / Part A", "IC_Mod_Vagina.png"),
    ("anus", "部位 B / Part B", "IC_Mod_Anus.png"),
)

MANAGED_TAG_BLENDER = "; @spf-managed:blender"
MANAGED_TAG_UE = "; @spf-managed:ue"


def slugify(text: str, fallback: str = "Item") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", text.strip()).strip("_")
    return cleaned or fallback


def normalize_ue_path(raw: str) -> str:
    """Normalize copied UE reference paths like SkeletalMesh'/Game/A/B.B' -> /Game/A/B."""
    s = raw.strip()
    if not s:
        return ""
    # Strip outer quotes only if wrapped symmetrically (e.g. "SkeletalMesh'/Game/...'" or "/Game/...")
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1].strip()
    # Strip class wrapper: SkeletalMesh'/Game/...' or /Script/Engine.SkeletalMesh'/Game/...'
    m = re.match(r"^[A-Za-z0-9_./]+['\"]([^'\"]+)['\"]$", s)
    if m:
        s = m.group(1).strip()
    s = s.strip('"').strip("'").replace("\\", "/")
    # Strip redundant duplicate asset suffix .AssetName unless it is a Blueprint _C class path
    if "." in s and not s.endswith("_C"):
        pkg, obj = s.rsplit(".", 1)
        leaf = pkg.rsplit("/", 1)[-1]
        if obj == leaf:
            s = pkg
    return s


def fmt_float(v: float, digits: int = 3) -> str:
    if abs(v) < 1e-6:
        return "0"
    txt = f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return txt or "0"


@dataclass
class IniEntry:
    key: str
    value: str
    multiline: List[str] = field(default_factory=list)
    leading_comments: List[str] = field(default_factory=list)

    def full_value(self, joiner: str = "\n") -> str:
        parts = []
        if self.value:
            parts.append(self.value)
        parts.extend(self.multiline)
        return joiner.join(parts)

    def render(self) -> List[str]:
        out = list(self.leading_comments)
        if self.multiline:
            if self.value:
                out.append(f"{self.key}={self.value}")
            else:
                out.append(f"{self.key}=")
            for ml in self.multiline:
                out.append(f"    {ml}")
        else:
            out.append(f"{self.key}={self.value}")
        return out


@dataclass
class IniSection:
    name: str
    entries: List[IniEntry] = field(default_factory=list)
    leading_comments: List[str] = field(default_factory=list)
    trailing_comments: List[str] = field(default_factory=list)

    def get(self, key: str, default: str = "") -> str:
        kl = key.lower()
        for e in self.entries:
            if e.key.lower() == kl:
                return e.value
        return default

    def get_multiline_joined(self, key: str, sep: str = ",") -> str:
        kl = key.lower()
        for e in self.entries:
            if e.key.lower() == kl:
                parts = []
                if e.value.strip():
                    parts.append(e.value.strip())
                for ml in e.multiline:
                    if ml.strip():
                        parts.append(ml.strip())
                return sep.join(parts)
        return ""

    def get_bool(self, key: str, default: bool = False) -> bool:
        val = self.get(key, "").strip().lower()
        if not val:
            return default
        return val in ("1", "true", "yes", "on")

    def get_int(self, key: str, default: int = 0) -> int:
        try:
            return int(float(self.get(key, "").strip()))
        except (ValueError, TypeError):
            return default

    def get_float(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self.get(key, "").strip())
        except (ValueError, TypeError):
            return default

    def set(self, key: str, value: str, multiline: Optional[Sequence[str]] = None) -> None:
        kl = key.lower()
        ml = list(multiline) if multiline else []
        for e in self.entries:
            if e.key.lower() == kl:
                e.value = value
                e.multiline = ml
                return
        self.entries.append(IniEntry(key=key, value=value, multiline=ml))

    def remove(self, key: str) -> None:
        kl = key.lower()
        self.entries = [e for e in self.entries if e.key.lower() != kl]

    def has_comment_marker(self, marker: str) -> bool:
        ml = marker.lower()
        return any(ml in c.lower() for c in self.leading_comments)

    def render(self) -> List[str]:
        out: List[str] = []
        out.extend(self.leading_comments)
        out.append(f"[{self.name}]")
        for e in self.entries:
            out.extend(e.render())
        out.extend(self.trailing_comments)
        return out


@dataclass
class IniDocument:
    header_comments: List[str] = field(default_factory=list)
    sections: List[IniSection] = field(default_factory=list)
    source_path: str = ""

    def find_section(self, name: str) -> Optional[IniSection]:
        nl = name.lower()
        for sec in self.sections:
            if sec.name.lower() == nl:
                return sec
        return None

    def find_sections_by_prefix(self, prefix: str) -> List[IniSection]:
        pl = prefix.lower()
        return [s for s in self.sections if s.name.lower().startswith(pl)]

    def upsert_section(self, section: IniSection) -> None:
        nl = section.name.lower()
        for i, existing in enumerate(self.sections):
            if existing.name.lower() == nl:
                self.sections[i] = section
                return
        self.sections.append(section)

    def remove_sections(self, predicate) -> int:
        before = len(self.sections)
        self.sections = [s for s in self.sections if not predicate(s)]
        return before - len(self.sections)

    def render(self) -> str:
        blocks: List[str] = []
        hdr = [line for line in self.header_comments]
        while hdr and not hdr[-1].strip():
            hdr.pop()
        if hdr:
            blocks.append("\n".join(hdr))
        for sec in self.sections:
            rendered = sec.render()
            while rendered and not rendered[-1].strip():
                rendered.pop()
            if rendered:
                blocks.append("\n".join(rendered))
        return "\n\n".join(blocks).rstrip() + "\n"


def _strip_inline_comment(val: str) -> str:
    """Strip trailing inline `;` comments outside double quotes (matches SPF C++ parser)."""
    in_q = False
    for i, ch in enumerate(val):
        if ch == '"':
            in_q = not in_q
        elif not in_q and ch == ";":
            return val[:i].strip()
    return val.strip()


def parse_ini_text(text: str, source_path: str = "") -> IniDocument:
    doc = IniDocument(source_path=source_path)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    pending_comments: List[str] = []
    current_sec: Optional[IniSection] = None
    last_entry: Optional[IniEntry] = None

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            if current_sec is None:
                if doc.header_comments or pending_comments:
                    pending_comments.append("")
            else:
                if pending_comments:
                    current_sec.trailing_comments.extend(c for c in pending_comments if c.strip())
                    pending_comments = []
                if last_entry is not None and last_entry.value != "":
                    last_entry = None
            continue

        if stripped.startswith(";") or stripped.startswith("#"):
            if last_entry is not None and last_entry.value == "" and (raw.startswith(" ") or raw.startswith("\t")):
                continue
            pending_comments.append(raw.rstrip())
            continue

        if stripped.startswith("[") and stripped.endswith("]") and len(stripped) > 2:
            if current_sec is None and pending_comments:
                # Split file banner vs section leading comments if blank line existed
                split_idx = -1
                for i, c in enumerate(pending_comments):
                    if not c.strip():
                        split_idx = i
                if split_idx >= 0:
                    doc.header_comments.extend(pending_comments[:split_idx])
                    sec_comments = [c for c in pending_comments[split_idx + 1 :] if c.strip()]
                else:
                    # Keep comments with @spf-managed or right above first section appropriately
                    if any("@spf-managed" in c.lower() for c in pending_comments):
                        sec_comments = list(pending_comments)
                    else:
                        doc.header_comments.extend(pending_comments)
                        sec_comments = []
            else:
                sec_comments = [c for c in pending_comments if c.strip()]
            pending_comments = []
            current_sec = IniSection(name=stripped[1:-1].strip(), leading_comments=sec_comments)
            doc.sections.append(current_sec)
            last_entry = None
            continue

        # Indented multiline continuation for previous key (e.g., meshes= / code= / do=)
        if (raw.startswith(" ") or raw.startswith("\t")) and last_entry is not None and current_sec is not None:
            clean_ml = _strip_inline_comment(stripped)
            if clean_ml:
                last_entry.multiline.append(clean_ml)
            continue

        if "=" in raw and current_sec is not None:
            k, v = raw.split("=", 1)
            entry = IniEntry(
                key=k.strip(),
                value=_strip_inline_comment(v),
                leading_comments=[c for c in pending_comments if c.strip()],
            )
            pending_comments = []
            current_sec.entries.append(entry)
            last_entry = entry
            continue

        # Fallback: preserve unrecognized line as comment
        pending_comments.append(raw.rstrip())

    if pending_comments:
        if current_sec is not None:
            current_sec.trailing_comments.extend(c for c in pending_comments if c.strip())
        else:
            doc.header_comments.extend(pending_comments)

    return doc


def load_ini_file(path: str) -> IniDocument:
    p = Path(path)
    if not p.is_file():
        return IniDocument(source_path=str(p))
    return parse_ini_text(p.read_text(encoding="utf-8-sig"), source_path=str(p))


def save_ini_file(doc: IniDocument, path: str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = doc.render()
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, p)
    doc.source_path = str(p)
    return str(p)


def merge_managed_sections(
    base_doc: IniDocument,
    new_sections: Sequence[IniSection],
    managed_tag: str,
    replace_prefixes: Sequence[str] = (),
    replace_exact_names: Sequence[str] = (),
) -> IniDocument:
    """Losslessly update `base_doc` with `new_sections`.

    - Any section explicitly matching `replace_exact_names` is replaced in place.
    - Any existing section bearing `managed_tag` OR matching `replace_prefixes`
      (when the new output supplies replacements for that tool) is updated cleanly.
    - All other sections (other tool's sections + hand-written [Rule*]/[Action*]/[Spring*])
      remain 100% untouched!
    """
    exact_set = {n.lower() for n in replace_exact_names}
    prefix_tuple = tuple(p.lower() for p in replace_prefixes)
    new_by_name = {s.name.lower(): s for s in new_sections}

    # Remove previously auto-generated sections owned by this tool that are no longer present
    def should_prune(sec: IniSection) -> bool:
        nl = sec.name.lower()
        if nl in new_by_name:
            return False  # Will be replaced in place below
        if sec.has_comment_marker(managed_tag):
            return True
        if managed_tag == MANAGED_TAG_BLENDER and sec.has_comment_marker("@spf-recipe:"):
            return True
        if prefix_tuple and any(nl.startswith(pf) for pf in prefix_tuple):
            return True
        return False

    base_doc.remove_sections(should_prune)

    # Replace existing matching sections in place to preserve file order, append new ones
    inserted = set()
    for i, sec in enumerate(base_doc.sections):
        nl = sec.name.lower()
        if nl in new_by_name:
            base_doc.sections[i] = new_by_name[nl]
            inserted.add(nl)

    # Keep [Mod] and [Target*] near the very top if newly added
    top_insert_idx = 0
    for sec in new_sections:
        nl = sec.name.lower()
        if nl in inserted:
            continue
        if nl == "mod" or nl.startswith("target"):
            base_doc.sections.insert(top_insert_idx, sec)
            top_insert_idx += 1
        elif nl in exact_set:
            base_doc.sections.append(sec)
        else:
            base_doc.sections.append(sec)
        inserted.add(nl)

    return base_doc


def find_spf_validate_exe(hint_path: str = "") -> str:
    candidates: List[Path] = []
    if hint_path and hint_path.strip():
        candidates.append(Path(hint_path.strip()))
    env_p = os.environ.get("SPF_VALIDATE_EXE", "").strip()
    if env_p:
        candidates.append(Path(env_p))
    # Search relative to this file (sibling SPF repo layout)
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidates.append(parent / "SPF" / "bin" / "tools" / "spf_validate.exe")
        candidates.append(parent / "bin" / "tools" / "spf_validate.exe")

    for cand in candidates:
        try:
            if cand.is_file():
                return str(cand)
        except OSError:
            pass
    found = shutil.which("spf_validate.exe") or shutil.which("spf_validate")
    return found or ""


def validate_mod_ini(ini_path: str, validate_exe_hint: str = "") -> Tuple[bool, str]:
    """Run SPF's native C++ compiler validator (`spf_validate.exe`) on `ini_path`.

    Returns (ok, output_text). If `spf_validate.exe` is not installed, performs a
    lightweight Python structural check and notes that the native validator was skipped.
    """
    exe = find_spf_validate_exe(validate_exe_hint)
    if exe:
        try:
            exe_path = Path(exe).resolve()
            run_cwd = None
            for p in exe_path.parents:
                if (p / "assets" / "icons" / "builtin").is_dir():
                    run_cwd = str(p)
                    break
            res = subprocess.run(
                [str(exe_path), ini_path],
                cwd=run_cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            combined = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
            ok = res.returncode == 0
            return ok, combined or ("OK" if ok else f"exit={res.returncode}")
        except Exception as exc:
            return False, f"Failed to run spf_validate.exe: {exc}"

    # Fallback Python structural validation
    doc = load_ini_file(ini_path)
    issues: List[str] = []
    mod = doc.find_section("Mod")
    if mod is None:
        issues.append("Missing required [Mod] section")
    else:
        if not mod.get("id"):
            issues.append("[Mod] missing required 'id='")
        if mod.get("format", "1") != "1":
            issues.append(f"[Mod] unsupported format={mod.get('format')}")
    for sec in doc.sections:
        if sec.name.lower().startswith("morph") and not sec.get("channel") and sec.get("morph"):
            issues.append(f"[{sec.name}] uses 'morph=' instead of 'channel='")
        if sec.name.lower().startswith("target") and not sec.get_multiline_joined("meshes") and sec.get("mesh"):
            issues.append(f"[{sec.name}] uses 'mesh=' instead of 'meshes='")
    if issues:
        return False, "Python fallback validator issues:\n- " + "\n- ".join(issues)
    return True, "Python fallback check passed (spf_validate.exe not found; configure path in settings for full bytecode check)."


def detect_aurora_mods_dir(hint_dir: str = "") -> str:
    candidates: List[Path] = []
    if hint_dir and hint_dir.strip():
        candidates.append(Path(hint_dir.strip()))
    env_p = os.environ.get("SPF_AURORA_MODS_DIR", "").strip()
    if env_p:
        candidates.append(Path(env_p))
    # Common Silver Palace game install paths across drives
    for drive in ("C", "D", "E", "F", "G"):
        for sub in (
            r"SilverPalace\SilverPalace\Content\Paks\AuroraMods",
            r"Games\SilverPalace\SilverPalace\Content\Paks\AuroraMods",
            r"Program Files\SilverPalace\SilverPalace\Content\Paks\AuroraMods",
        ):
            candidates.append(Path(f"{drive}:\\{sub}"))
    for cand in candidates:
        try:
            if cand.is_dir():
                return str(cand)
        except OSError:
            pass
    return ""


def hot_deploy_mod_ini(
    src_ini_path: str,
    aurora_mods_dir: str,
    mod_subdir: str,
) -> Tuple[bool, str]:
    """Copy `mod.ini` directly into `<AuroraMods>/<mod_subdir>/mod.ini` to trigger live SPF F10 hot reload."""
    if not aurora_mods_dir or not os.path.isdir(aurora_mods_dir):
        return False, "未找到 AuroraMods 目录，请在插件设置中指定路径"
    sub = mod_subdir.strip().strip("\\/")
    if not sub:
        return False, "未指定目标 Mod 子文件夹名"
    dst_dir = Path(aurora_mods_dir) / sub
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_ini = dst_dir / "mod.ini"
    src_p = Path(src_ini_path).resolve()
    dst_p = dst_ini.resolve()
    if src_p != dst_p:
        shutil.copy2(src_p, dst_p)
    return True, str(dst_p)
