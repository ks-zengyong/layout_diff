"""Apply the RC2 fix to DomainMapper_Impl.cxx — single-line spacing floor at 115."""
path = r"C:\Users\A\lo\libo-core\sw\source\writerfilter\dmapper\DomainMapper_Impl.cxx"

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

old = '''                    aSpacing.Mode = style::LineSpacingMode::PROP;
                    // reinterpret the already set value
                    aSpacing.Height = sal_Int16(
                        round(aSpacing.Height * 100.0
                            / ConversionHelper::convertTwipToMm100_Limited(nSingleLineSpacing)));'''

new = '''                    aSpacing.Mode = style::LineSpacingMode::PROP;
                    // reinterpret the already set value.
                    // tdf#XXXXX: MS Word applies ~115% of font height as minimum
                    // for single-line spacing (w:line=240, lineRule=auto). Without
                    // this floor, CalcLineSpacing_() has nothing to multiply by its
                    // *1.15 factor and produces zero leading — causing per-line
                    // height deficit that accumulates into large Y_OFFSET drift.
                    aSpacing.Height = std::max(
                        sal_Int16(round(aSpacing.Height * 100.0
                            / ConversionHelper::convertTwipToMm100_Limited(nSingleLineSpacing))),
                        sal_Int16(115));'''

if old in content:
    content = content.replace(old, new, 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("OK: Applied RC2 fix to DomainMapper_Impl.cxx")
else:
    print("ERROR: old_string not found in file")
