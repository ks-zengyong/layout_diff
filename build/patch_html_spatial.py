path = r'src/pdf_geometry_extractor.py'
with open(path, encoding='utf-8') as f:
    c = f.read()

old = "                html += '</div>'  # block\n            html += '</div>'  # page"
new = """                html += '</div>'  # block

            # spatial_diffs
            sd_list = pg.get("spatial_diffs", [])
            if sd_list:
                html += f'<div style="background:#f8f8ff;padding:8px;margin-top:8px;border-radius:4px">'
                html += f'<b>Images &amp; Drawings ({len(sd_list)} diffs)</b>'
                for sd in sd_list:
                    t = sd["type"]
                    elem = sd.get("element","?")
                    ysd = sd.get("delta_y_pt", sd.get("delta_x_pt", ""))
                    html += f'<div style="font-size:.85em;padding:2px 0">'
                    if "MISSING" in t:
                        bb = sd.get("baseline_bbox", sd.get("baseline_rect", []))
                        html += f'MISSING [{elem}] MS bbox={[round(x,1) for x in bb]}'
                    elif "EXTRA" in t:
                        bb = sd.get("candidate_bbox", sd.get("candidate_rect", []))
                        html += f'EXTRA [{elem}] LO bbox={[round(x,1) for x in bb]}'
                    else:
                        bb_ms = sd.get("baseline_bbox", sd.get("baseline_rect", []))
                        bb_lo = sd.get("candidate_bbox", sd.get("candidate_rect", []))
                        html += f'{t} [{elem}] Y={ysd:+.2f}pt MS={[round(x,1) for x in bb_ms]} LO={[round(x,1) for x in bb_lo]}'
                    html += '</div>'
                html += '</div>'

            html += '</div>'  # page"""

if old in c:
    c = c.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(c)
    print("OK: HTML spatial rendering added")
else:
    print("ERROR: anchor not found")
    import re
    for i, line in enumerate(c.splitlines()):
        if "block" in line and "html" in line:
            print(f"  {i+1}: {line}")
