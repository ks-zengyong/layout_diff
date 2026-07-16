#!/usr/bin/env python3
"""
verify_fonts.py — 验证系统中关键字体度量（Windows / Linux）

使用 fontTools 检查 OS/2 / hhea，避免字体驱动的布局误判。
"""

import os
import sys
from pathlib import Path
from fontTools.ttLib import TTFont

FONTS_TO_CHECK = [
    "Calibri", "Cambria", "Times New Roman", "Arial",
    "Calibri Bold", "Cambria Bold",
    "Calibri Italic", "Times New Roman Bold",
]

# approximate filename stems used on Windows
WIN_NAME_MAP = {
    "Calibri": ["calibri"],
    "Calibri Bold": ["calibrib"],
    "Calibri Italic": ["calibrii"],
    "Cambria": ["cambria"],
    "Cambria Bold": ["cambriab"],
    "Times New Roman": ["times", "timesnr"],
    "Times New Roman Bold": ["timesbd"],
    "Arial": ["arial"],
}

SUGGESTED_PATHS_LINUX = [
    Path("/usr/share/fonts/truetype/msttcorefonts/"),
    Path("/usr/local/share/fonts/"),
    Path.home() / ".fonts",
    Path.home() / ".local/share/fonts",
]


def _windows_font_dirs():
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    dirs = [windir / "Fonts"]
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
    if local.parent.exists():
        dirs.append(local)
    return dirs


def _scan_dir_for_name(base: Path, name: str) -> Path | None:
    if not base.exists():
        return None
    stems = WIN_NAME_MAP.get(name, [name.replace(" ", "")])
    lowered = {s.lower() for s in stems}
    lowered.add(name.lower().replace(" ", ""))
    for ext in (".ttf", ".otf", ".ttc"):
        for p in base.glob(f"*{ext}"):
            if p.stem.lower() in lowered or name.lower() in p.stem.lower():
                return p
    return None


def find_font_file(name: str) -> Path | None:
    import subprocess

    try:
        result = subprocess.run(
            ["fc-list", f":family={name}", "file"],
            capture_output=True, text=True, timeout=10,
        )
        if result.stdout.strip():
            first = result.stdout.strip().split("\n")[0]
            path_part = first.split(":")[0].strip()
            if path_part:
                return Path(path_part)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    if os.name == "nt":
        for d in _windows_font_dirs():
            hit = _scan_dir_for_name(d, name)
            if hit:
                return hit

    for base in SUGGESTED_PATHS_LINUX:
        hit = _scan_dir_for_name(Path(base), name)
        if hit:
            return hit
        # also exact filename
        base = Path(base)
        if base.exists():
            for ext in (".ttf", ".otf", ".ttc"):
                candidate = base / f"{name}{ext}"
                if candidate.exists():
                    return candidate
    return None


def get_metrics(tt: TTFont) -> dict:
    os2 = tt["OS/2"]
    hhea = tt.get("hhea", None)
    return {
        "sTypoAscender": os2.sTypoAscender,
        "sTypoDescender": os2.sTypoDescender,
        "sTypoLineGap": os2.sTypoLineGap,
        "usWinAscent": os2.usWinAscent,
        "usWinDescent": os2.usWinDescent,
        "xAvgCharWidth": getattr(os2, "xAvgCharWidth", None),
        "unitsPerEm": tt["head"].unitsPerEm,
        "hheaAscender": hhea.ascent if hhea else None,
        "hheaDescender": hhea.descent if hhea else None,
        "hheaLineGap": hhea.lineGap if hhea else None,
    }


def main():
    print("=" * 60)
    print("Font Metrics Verification")
    print("=" * 60)

    missing = []
    for name in FONTS_TO_CHECK:
        path = find_font_file(name)
        if not path:
            print(f"[WARN] {name}: NOT FOUND on this system")
            missing.append(name)
            continue
        try:
            # TTC may need fontNumber
            tt = TTFont(path, fontNumber=0) if path.suffix.lower() == ".ttc" else TTFont(path)
            m = get_metrics(tt)
            print(f"\n{name}  ({path})")
            print(f"  unitsPerEm:     {m['unitsPerEm']}")
            print(f"  sTypoAscender:  {m['sTypoAscender']}")
            print(f"  sTypoDescender: {m['sTypoDescender']}")
            print(f"  sTypoLineGap:   {m['sTypoLineGap']}")
            print(f"  usWinAscent:    {m['usWinAscent']}")
            print(f"  usWinDescent:   {m['usWinDescent']}")
            if m["hheaAscender"] is not None:
                print(f"  hheaAscender:   {m['hheaAscender']}")
                print(f"  hheaDescender:  {m['hheaDescender']}")
                print(f"  hheaLineGap:    {m['hheaLineGap']}")
            tt.close()
        except Exception as e:
            print(f"[ERROR] {name} ({path}): {e}")

    if missing:
        print(f"\n[!] Missing fonts ({len(missing)}): {', '.join(missing)}")
        if os.name == "nt":
            print("    Install fonts under C:\\Windows\\Fonts or user Fonts folder.")
        else:
            print("    Install: sudo apt install ttf-mscorefonts-installer")
            print("    Or copy .ttf to /usr/local/share/fonts/ and run fc-cache -fv")
        return 1

    print("\n" + "=" * 60)
    print("Font metrics checked. Compare OS/2 and hhea between MS and LO hosts.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
