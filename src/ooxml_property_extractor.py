"""
ooxml_property_extractor.py — 从解包的 docx 中提取指定段落的 OOXML 属性

针对差异段落，提取 w:pPr 和 w:rPr，与 LO 导入后的内部属性对照。

依赖: pip install lxml

用法:
    python ooxml_property_extractor.py --docx sample.docx --paragraphs 0,5,12
"""

import zipfile
import json
from lxml import etree
from typing import Dict, List

# OOXML namespace map
NS = {
    'w':   'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'r':   'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'mc':  'http://schemas.openxmlformats.org/markup-compatibility/2006',
    'w14': 'http://schemas.microsoft.com/office/word/2010/wordml',
    'w15': 'http://schemas.microsoft.com/office/word/2012/wordml',
    'wp':  'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
    'a':   'http://schemas.openxmlformats.org/drawingml/2006/main',
}

W_NS = f'{{{NS["w"]}}}'


def extract_paragraph_props(docx_path: str, para_indices: List[int]) -> Dict:
    """从 docx 中提取指定索引的段落属性"""
    result = {}
    with zipfile.ZipFile(docx_path, 'r') as z:
        with z.open('word/document.xml') as f:
            tree = etree.parse(f)
            root = tree.getroot()
            paragraphs = root.findall('.//w:p', NS)

            for idx in para_indices:
                if idx >= len(paragraphs):
                    continue
                para = paragraphs[idx]
                props = {}

                # w:pPr → 段落属性
                pPr = para.find('./w:pPr', NS)
                if pPr is not None:
                    props['pPr'] = parse_pPr(pPr)

                # w:r → 每个 run 的属性
                runs = []
                for run in para.findall('./w:r', NS):
                    run_props = {}
                    rPr = run.find('./w:rPr', NS)
                    if rPr is not None:
                        run_props['rPr'] = parse_rPr(rPr)
                    t = run.find('./w:t', NS)
                    if t is not None and t.text:
                        run_props['text'] = t.text
                    runs.append(run_props)
                props['runs'] = runs
                result[str(idx)] = props

    return result


def parse_pPr(pPr: etree.Element) -> Dict:
    """解析段落属性，返回可读字典"""
    props = {}
    for child in pPr:
        tag = etree.QName(child).localname
        if tag == 'spacing':
            props['spacing'] = {
                k: child.get(f'{W_NS}{k}')
                for k in ['before', 'after', 'line', 'lineRule']
                if child.get(f'{W_NS}{k}')
            }
        elif tag == 'jc':
            props['alignment'] = child.get(f'{W_NS}val')
        elif tag == 'ind':
            props['indent'] = {
                k: child.get(f'{W_NS}{k}')
                for k in ['left', 'right', 'firstLine', 'hanging']
                if child.get(f'{W_NS}{k}')
            }
        elif tag == 'keepNext':
            props['keepNext'] = True
        elif tag == 'keepLines':
            props['keepLines'] = True
        elif tag == 'pageBreakBefore':
            props['pageBreakBefore'] = True
        elif tag == 'widowControl':
            props['widowControl'] = child.get(f'{W_NS}val') != 'off'
    return props


def parse_rPr(rPr: etree.Element) -> Dict:
    """解析 run 属性"""
    props = {}
    for child in rPr:
        tag = etree.QName(child).localname
        if tag == 'rFonts':
            props['font'] = {
                k: child.get(f'{W_NS}{k}')
                for k in ['ascii', 'hAnsi', 'eastAsia', 'cs',
                          'asciiTheme', 'hAnsiTheme']
                if child.get(f'{W_NS}{k}')
            }
        elif tag == 'sz':
            props['size'] = child.get(f'{W_NS}val')  # half-points
        elif tag == 'szCs':
            props['sizeCs'] = child.get(f'{W_NS}val')
        elif tag == 'spacing':
            props['charSpacing'] = child.get(f'{W_NS}val')
        elif tag == 'b':
            props['bold'] = True
        elif tag == 'i':
            props['italic'] = True
    return props


def extract_compatibility_settings(docx_path: str) -> Dict:
    """提取 word/settings.xml 中的兼容性选项"""
    with zipfile.ZipFile(docx_path, 'r') as z:
        try:
            with z.open('word/settings.xml') as f:
                tree = etree.parse(f)
                root = tree.getroot()
                compat = root.find('.//w:compat', NS)
                if compat is None:
                    return {}
                return {
                    etree.QName(child).localname:
                        child.get(f'{W_NS}val', 'true')
                    for child in compat
                }
        except KeyError:
            return {}


def extract_all_paragraph_props(docx_path: str) -> List[Dict]:
    """提取文档中所有段落属性（用于整体分析）"""
    result = []
    with zipfile.ZipFile(docx_path, 'r') as z:
        with z.open('word/document.xml') as f:
            tree = etree.parse(f)
            root = tree.getroot()
            paragraphs = root.findall('.//w:p', NS)

            for i, para in enumerate(paragraphs):
                entry = {"index": i}
                pPr = para.find('./w:pPr', NS)
                if pPr is not None:
                    entry['pPr'] = parse_pPr(pPr)
                # 仅记录第一个 run 的字体信息
                first_run = para.find('./w:r', NS)
                if first_run is not None:
                    rPr = first_run.find('./w:rPr', NS)
                    if rPr is not None:
                        entry['firstRun_rPr'] = parse_rPr(rPr)
                    t = first_run.find('./w:t', NS)
                    if t is not None and t.text:
                        entry['firstText'] = t.text[:80]
                result.append(entry)
    return result


def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="Extract OOXML paragraph properties from a DOCX file"
    )
    parser.add_argument("--docx", required=True, help="Path to .docx")
    parser.add_argument("--paragraphs", default="0,1,2",
                        help="Comma-separated paragraph indices")
    parser.add_argument("--all", action="store_true",
                        help="Extract all paragraphs")
    parser.add_argument("--compat", action="store_true",
                        help="Show compatibility settings only")
    args = parser.parse_args()

    if args.compat:
        compat = extract_compatibility_settings(args.docx)
        print(json.dumps({"compatibilitySettings": compat},
                         indent=2, ensure_ascii=False))
        return

    if args.all:
        props = extract_all_paragraph_props(args.docx)
        print(json.dumps({"paragraphCount": len(props), "paragraphs": props},
                         indent=2, ensure_ascii=False))
    else:
        indices = [int(x.strip()) for x in args.paragraphs.split(",")]
        props = extract_paragraph_props(args.docx, indices)
        compat = extract_compatibility_settings(args.docx)
        output = {"paragraphs": props, "compatibilitySettings": compat}
        print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
