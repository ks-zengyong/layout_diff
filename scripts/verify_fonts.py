#!/usr/bin/env python3
"""
verify_fonts.py — 验证两套环境中的字体度量一致性

使用 fontTools 检查关键 OS/2 表度量值，确保 MS Word 和 LO Writer
使用完全相同的字体文件。

依赖: pip install fonttools
"""

import sys
from pathlib import Path
from fontTools.ttLib import TTFont

FONTS_TO_CHECK = ['Calibri', 'Cambria', 'Times New Roman', 'Arial',
                  'Calibri Bold', 'Cambria Bold',
                  'Calibri Italic', 'Times New Roman Bold']

SUGGESTED_PATHS_LINUX = [
    '/usr/share/fonts/truetype/msttcorefonts/',
    '/usr/local/share/fonts/',
    Path.home() / '.fonts/',
]


def find_font_file(name: str) -> Path | None:
    """在系统字体目录中查找字体文件"""
    # 在 PATH 中搜索 fc-list 相似逻辑
    import subprocess
    try:
        result = subprocess.run(
            ['fc-list', f':family={name}', 'file'],
            capture_output=True, text=True
        )
        if result.stdout.strip():
            # 取第一个匹配
            first = result.stdout.strip().split('\n')[0]
            path_part = first.split(':')[0].strip()
            return Path(path_part)
    except FileNotFoundError:
        pass

    # 备用手动搜索
    for base in SUGGESTED_PATHS_LINUX:
        base = Path(base)
        if not base.exists():
            continue
        for ext in ('.ttf', '.otf', '.ttc'):
            candidate = base / f"{name}{ext}"
            if candidate.exists():
                return candidate
    return None


def get_metrics(tt: TTFont) -> dict:
    """提取关键字体度量"""
    os2 = tt['OS/2']
    hhea = tt.get('hhea', None)
    return {
        'sTypoAscender':  os2.sTypoAscender,
        'sTypoDescender': os2.sTypoDescender,
        'sTypoLineGap':   os2.sTypoLineGap,
        'usWinAscent':    os2.usWinAscent,
        'usWinDescent':   os2.usWinDescent,
        'xAvgCharWidth':  getattr(os2, 'xAvgCharWidth', None),
        'unitsPerEm':     tt['head'].unitsPerEm,
        'hheaAscender':   hhea.ascent if hhea else None,
        'hheaDescender':  hhea.descent if hhea else None,
        'hheaLineGap':    hhea.lineGap if hhea else None,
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
            tt = TTFont(path)
            m = get_metrics(tt)
            print(f"\n{name}  ({path.name})")
            print(f"  unitsPerEm:     {m['unitsPerEm']}")
            print(f"  sTypoAscender:  {m['sTypoAscender']}")
            print(f"  sTypoDescender: {m['sTypoDescender']}")
            print(f"  sTypoLineGap:   {m['sTypoLineGap']}")
            print(f"  usWinAscent:    {m['usWinAscent']}")
            print(f"  usWinDescent:   {m['usWinDescent']}")
            if m['hheaAscender'] is not None:
                print(f"  hheaAscender:   {m['hheaAscender']}")
                print(f"  hheaDescender:  {m['hheaDescender']}")
                print(f"  hheaLineGap:    {m['hheaLineGap']}")
            tt.close()
        except Exception as e:
            print(f"[ERROR] {name} ({path}): {e}")

    if missing:
        print(f"\n[!] Missing fonts ({len(missing)}): {', '.join(missing)}")
        print("    Install: sudo apt install ttf-mscorefonts-installer")
        print("    Or copy .ttf files to /usr/local/share/fonts/ and run fc-cache -fv")
        return 1

    print("\n" + "=" * 60)
    print("Font metrics checked. Compare these values between MS Word")
    print("and LO Writer environments. All OS/2 and hhea values must")
    print("match exactly to avoid font-driven layout differences.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
