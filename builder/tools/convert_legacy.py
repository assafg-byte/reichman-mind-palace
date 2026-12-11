#!/usr/bin/env python3
"""One-off: convert an old Gemini-written lecture page (partAData/partBData arrays)
into a scene.json v0.2 draft. It copies only what the old page holds. Fields the old
page never had (sources, attributes, story, scene name) stay empty on purpose, so
`build.py check` lists exactly what Gemini still has to fill in.

usage: convert_legacy.py OLD_PAGE.html OUT_scene.json [--extras extras.json]
"""
import html
import json
import re
import sys
from pathlib import Path


def js_literal_to_json(src):
    """Quote bare object keys and drop trailing commas, never touching string contents."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "\"'":
            j, buf = i + 1, []
            while j < n and src[j] != c:
                if src[j] == "\\":
                    buf.append(src[j:j + 2]); j += 2; continue
                buf.append(src[j]); j += 1
            s = "".join(buf)
            if c == "'":
                s = s.replace('\\"', '"').replace('"', '\\"').replace("\\'", "'")
            out.append('"' + s + '"'); i = j + 1; continue
        m = re.match(r"[A-Za-z_]\w*", src[i:])
        if m:
            word = m.group(0)
            k = i + len(word)
            while k < n and src[k] in " \t\r\n":
                k += 1
            if k < n and src[k] == ":":
                out.append('"' + word + '"')
            else:
                out.append(word)
            i += len(word); continue
        if c == ",":
            k = i + 1
            while k < n and src[k] in " \t\r\n":
                k += 1
            if k < n and src[k] in "]}":
                i += 1; continue
        out.append(c); i += 1
    return json.loads("".join(out))


def grab_array(text, name):
    m = re.search(r"const\s+" + name + r"\s*=\s*\[", text)
    if not m:
        return []
    i = m.end() - 1
    depth, j, in_str = 0, i, None
    while j < len(text):
        ch = text[j]
        if in_str:
            if ch == "\\":
                j += 2; continue
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return js_literal_to_json(text[i:j + 1])
        j += 1
    raise SystemExit(f"{name}: no closing bracket")


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def grab(text, pattern):
    m = re.search(pattern, text, re.S)
    return strip_tags(m.group(1)) if m else ""


def main():
    old, out = Path(sys.argv[1]), Path(sys.argv[2])
    extras = {}
    if "--extras" in sys.argv:
        extras = json.loads(Path(sys.argv[sys.argv.index("--extras") + 1]).read_text(encoding="utf-8"))
    t = old.read_text(encoding="utf-8")
    badge = grab(t, r'class="course-badge">(.*?)</div>')
    h1 = grab(t, r"<h1>(.*?)</h1>")
    lec = re.match(r"הרצאה\s+(\d+)\s*:\s*(.*)", h1)
    tabs = [strip_tags(x) for x in re.findall(r'class="tab-btn[^"]*"[^>]*>(.*?)</button>', t, re.S)]
    scripts = [strip_tags(x) for x in re.findall(r'class="script-text" id="script[AB]">(.*?)</div>', t, re.S)]
    audios = re.findall(r'<audio id="audio[AB]" controls src="([^"]+)"', t)
    intro = grab(t, r'class="counting-rule">(.*?)</div>')

    parts, offset = [], 0
    for idx, name in enumerate(["partAData", "partBData"]):
        rows = grab_array(t, name)
        if not rows:
            continue
        pid = "part_a" if idx == 0 else "part_b"
        zones, anchors = [], []
        for r in rows:
            zc = r.get("weekClass")
            if zc not in [z["id"] for z in zones]:
                zones.append({"id": zc, "label": re.sub(r"\s*\(.*?\)\s*$", "", r.get("week", "")).strip()})
            sym = r.get("symbol", "")
            m = re.search(r"\(([^()]*)\)\s*$", sym)
            concept = m.group(1).strip() if m else ""
            symbol = sym[:m.start()].strip() if m else sym.strip()
            hook = re.sub(r"^\s*קשר\s*:\s*", "", r.get("hook", ""))
            anchors.append({
                "num": r["num"] + offset, "zone": zc, "week_label": r.get("week", ""), "concept": concept,
                "core_symbol_id": None, "symbol": symbol, "attributes": [], "hook": hook,
                "fact": r.get("fact", ""), "fact_source": "",
                "pearl": {"text": r.get("pearl", ""), "source": ""},
                "pin": {"x": r.get("x"), "y": r.get("y"), "set_by": "ai"},
                "_legacy_num": r["num"],
            })
        offset += len(rows)
        parts.append({
            "id": pid, "title": tabs[idx] if idx < len(tabs) else pid,
            "scene": {"name": "", "description": ""},
            "image_file": f"lec{int(lec.group(1)) if lec else 0:02d}_{pid}.png",
            "reference_images_used": [], "zones": zones, "number_shapes": [], "anchors": anchors, "story": "",
            "audio_file": audios[idx] if idx < len(audios) else None,
            "podcast_script": scripts[idx] if idx < len(scripts) else "",
        })

    course, _, subtitle = badge.partition("|")
    scene = {
        "schema_version": "0.3",
        "is_legacy": True,
        "course": re.sub(r"\s*\d{4}\s*$", "", course).strip(),
        "lecture_num": int(lec.group(1)) if lec else 0,
        "lecture_title": lec.group(2).strip() if lec else h1,
        "lecture_subtitle": subtitle.strip(),
        "intro_note": intro,
        "parts": parts,
        "not_encoded": [],
        "lexicon_updates": {"new_core_symbols": [], "rejected_symbols": []},
        "audio": {"notebooklm_url": None, "audio_file": None, "audio_prompt_he_override": None},
    }
    # extras: facts read off the old page by hand (number shapes, core symbol ids)
    by_num = {a["num"]: a for p in parts for a in p["anchors"]}
    for num, cid in (extras.get("core_symbol_ids") or {}).items():
        by_num[int(num)]["core_symbol_id"] = cid
    for pid, shapes in (extras.get("number_shapes") or {}).items():
        for p in parts:
            if p["id"] == pid:
                p["number_shapes"] = shapes
    for p in parts:
        for a in p["anchors"]:
            a.pop("_legacy_num", None)
    out.write_text(json.dumps(scene, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {len(parts)} חלקים, {offset} עוגנים")


if __name__ == "__main__":
    main()
