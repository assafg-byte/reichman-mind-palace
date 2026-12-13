#!/usr/bin/env python3
"""Mind Palace builder: one fixed tool that turns scene.json (contract v0.2)
into the lecture HTML page, the NotebookLM source text, and lexicon updates.

Gemini only writes scene.json. This script never asks Gemini to touch HTML.

Subcommands
  check       scene.json [--post]          run the agreed checks (1-13 PRE, 14-17 POST)
  build       scene.json [--out F] [--embed] [--force]
                                           PRE+POST checks, then write the HTML page
                                           (--embed also writes a standalone copy with media inside)
  merge-pins  scene.json pins.json         merge pins; a set_by "user" pin is never overwritten by "ai"
  notebooklm  scene.json                   pin-by-pin source text + Hebrew audio prompt
  lexicon     scene.json [--write]         show (or write) the mind_palace_symbols.json update
  publish     scene.json [--dry-run]       checks 18-19: privacy allowlist, diff summary, explicit y before push

Standard library only. Python 3.9+.
"""
import argparse
import datetime as _dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA_VERSION = "0.3"
OLDER_SCHEMAS = ("0.2",)  # accepted with a warning
HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "template.html"
MAX_ANCHORS_PER_PART = 12
MAX_ATTRIBUTES = 5
MAX_REFERENCES = 3

# ---------------------------------------------------------------- helpers

def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def is_blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def find_repo_root(start):
    p = Path(start).resolve()
    for cand in [p] + list(p.parents):
        if (cand / ".git").exists():
            return cand
    return Path(start).resolve()


class Ctx:
    def __init__(self, scene_path, repo=None, lexicon=None):
        self.scene_path = Path(scene_path).resolve()
        self.base = self.scene_path.parent
        self.repo = Path(repo).resolve() if repo else find_repo_root(self.base)
        self.lexicon_path = Path(lexicon).resolve() if lexicon else self.repo / "mind_palace_symbols.json"
        self.state_dir = self.base / ".mp_state"
        self.scene = load_json(self.scene_path)

    def lexicon(self):
        if self.lexicon_path.exists():
            return load_json(self.lexicon_path)
        return None

    def snapshot_path(self):
        return self.state_dir / (self.scene_path.stem + ".user_pins.json")

    def default_html_name(self):
        s = self.scene
        num = s.get("lecture_num")
        num = f"{int(num):02d}" if isinstance(num, int) else str(num)
        title = re.sub(r"[^\w֐-׿]+", "_", str(s.get("lecture_title", ""))).strip("_")
        return f"הרצאה_{num}_{title}.html"

    def html_path(self, out=None):
        return Path(out).resolve() if out else self.base / self.default_html_name()


def make_ctx(a):
    """Build the context; --legacy is honoured only when the JSON itself says is_legacy: true."""
    ctx = Ctx(a.scene, a.repo, a.lexicon)
    ctx.legacy = bool(getattr(a, "legacy", False))
    if ctx.legacy and ctx.scene.get("is_legacy") is not True:
        raise SystemExit('--legacy מותר רק כש-scene.json עצמו מכיל "is_legacy": true. לא בודק.')
    return ctx


def anchors_of(scene):
    for part in scene.get("parts") or []:
        if not isinstance(part, dict):
            continue
        for a in part.get("anchors") or []:
            if isinstance(a, dict):
                yield part, a


# ---------------------------------------------------------------- checks

class Report:
    def __init__(self):
        self.rows = []  # (num, name, status, [messages])

    def add(self, num, name, errors=None, warnings=None, note=None):
        errors = errors or []
        warnings = warnings or []
        status = "FAIL" if errors else ("WARN" if warnings else "PASS")
        msgs = [f"  ✗ {e}" for e in errors] + [f"  ! {w}" for w in warnings]
        if note and not msgs:
            msgs = [f"  · {note}"]
        self.rows.append((num, name, status, msgs))

    @property
    def failed(self):
        return any(r[2] == "FAIL" for r in self.rows)

    def print(self, limit=12):
        for num, name, status, msgs in self.rows:
            print(f"[{status}] {num:>2}. {name}")
            for m in msgs[:limit]:
                print(m)
            if len(msgs) > limit:
                print(f"  ... ועוד {len(msgs) - limit}")
        fails = sum(1 for r in self.rows if r[2] == "FAIL")
        warns = sum(1 for r in self.rows if r[2] == "WARN")
        print(f"\nסיכום: {len(self.rows)} בדיקות, {fails} נכשלו, {warns} אזהרות")


ARROW_RE = re.compile(r"[←-⇿⟰-⟿⤀-⥿⬄-⬍⭠-⮕]|->|<-|=>|<=|-->|<--")
META_RE = re.compile(r"(פונטי|אטימולוגי|ויזואלי|לוגי|צורני|צלילי)\s*:|phonetic|etymolog|visual\s*bridge|logic\s*bridge", re.I)
ANCHOR_REQUIRED = ["num", "zone", "week_label", "concept", "core_symbol_id", "symbol",
                   "attributes", "hook", "fact", "fact_source", "pearl", "pin"]


def check_pre(ctx, rep):
    s = ctx.scene
    parts = s.get("parts") if isinstance(s.get("parts"), list) else []
    lex = ctx.lexicon()
    lex_symbols = (lex or {}).get("symbols", {}) if lex else {}

    legacy = getattr(ctx, "legacy", False)
    LEGACY_NOTE = " (הרצאה ישנה, --legacy)"

    # 1 required fields per anchor
    errs, warns = [], []
    for part, a in anchors_of(s):
        tag = f"{part.get('id')}#{a.get('num')}"
        for k in ANCHOR_REQUIRED:
            if k not in a:
                if legacy and k in ("attributes", "fact_source"):
                    warns.append(f"{tag}: חסר השדה {k}{LEGACY_NOTE}")
                else:
                    errs.append(f"{tag}: חסר השדה {k}")
            elif k not in ("core_symbol_id", "pin", "attributes", "pearl", "fact_source") and is_blank(a[k]):
                errs.append(f"{tag}: השדה {k} ריק")
        pearl = a.get("pearl")
        if "pearl" in a and (not isinstance(pearl, dict) or is_blank(pearl.get("text"))):
            errs.append(f"{tag}: pearl חייב להיות {{text, source}} עם text")
        if "attributes" in a and not isinstance(a["attributes"], list):
            errs.append(f"{tag}: attributes חייב להיות רשימה")
        elif "attributes" in a and not a["attributes"]:
            (warns if legacy else errs).append(f"{tag}: attributes ריק (צריך לפחות פרט אחד)" + (LEGACY_NOTE if legacy else ""))
    rep.add(1, "שדות חובה בכל עוגן", errs, warns)

    # 2 nums unique and continuous across the whole lecture
    nums = [a.get("num") for _, a in anchors_of(s)]
    errs = []
    if any(not isinstance(n, int) for n in nums):
        errs.append("num חייב להיות מספר שלם בכל עוגן")
    else:
        dup = sorted({n for n in nums if nums.count(n) > 1})
        if dup:
            errs.append(f"מספרים כפולים: {dup}")
        expected = list(range(1, len(nums) + 1))
        if sorted(nums) != expected:
            missing = sorted(set(expected) - set(nums))
            extra = sorted(set(nums) - set(expected))
            errs.append(f"המספור חייב לרוץ 1..{len(nums)} על כל ההרצאה. חסרים: {missing}, מיותרים: {extra}")
        if nums != sorted(nums):
            errs.append("העוגנים לא מסודרים בסדר עולה לפי num")
    rep.add(2, "מספור רציף 1..N על כל ההרצאה", errs)

    # 3 attributes max 5, each with source and bridge
    errs = []
    for part, a in anchors_of(s):
        tag = f"#{a.get('num')}"
        attrs = a.get("attributes") if isinstance(a.get("attributes"), list) else []
        if len(attrs) > MAX_ATTRIBUTES:
            errs.append(f"{tag}: {len(attrs)} פרטים, המקסימום {MAX_ATTRIBUTES}. לפצל לשני עוגנים")
        for i, at in enumerate(attrs, 1):
            if not isinstance(at, dict):
                errs.append(f"{tag} פרט {i}: לא אובייקט")
                continue
            for k in ("detail", "encoded_as", "bridge", "source"):
                if is_blank(at.get(k)):
                    errs.append(f"{tag} פרט {i}: חסר {k}")
            if at.get("kind") not in ("attribute", "prop"):
                errs.append(f"{tag} פרט {i}: kind חייב להיות attribute או prop")
    rep.add(3, "עד 5 פרטים לעוגן, לכל פרט מקור וגשר", errs)

    # 4 anchor zone exists in its part
    errs = []
    for part, a in anchors_of(s):
        zones = {z.get("id") for z in part.get("zones") or [] if isinstance(z, dict)}
        if a.get("zone") not in zones:
            errs.append(f"#{a.get('num')}: האזור {a.get('zone')!r} לא מוגדר בחלק {part.get('id')}")
    rep.add(4, "אזור העוגן קיים בחלק שלו", errs)

    # 5 core_symbol_id exists
    errs, warns = [], []
    new_ids = {c.get("id") for c in (s.get("lexicon_updates") or {}).get("new_core_symbols") or [] if isinstance(c, dict)}
    if lex is None:
        warns.append(f"לא נמצא מילון סמלים ב-{ctx.lexicon_path}")
    for part, a in anchors_of(s):
        cid = a.get("core_symbol_id")
        if cid and cid not in lex_symbols and cid not in new_ids:
            errs.append(f"#{a.get('num')}: core_symbol_id {cid!r} לא במילון ולא ב-new_core_symbols")
    rep.add(5, "core_symbol_id קיים במילון או בסמלים החדשים", errs, warns)

    # 6 lecture and part structure
    errs, warns = [], []
    if s.get("schema_version") in OLDER_SCHEMAS:
        warns.append(f"schema_version {s.get('schema_version')} ישן, הגרסה הנוכחית {SCHEMA_VERSION}")
    elif s.get("schema_version") != SCHEMA_VERSION:
        errs.append(f"schema_version צריך להיות {SCHEMA_VERSION}, נמצא {s.get('schema_version')!r}")
    if "is_legacy" in s and not isinstance(s.get("is_legacy"), bool):
        errs.append("is_legacy חייב להיות true או false")
    for k in ("lecture_subtitle", "intro_note"):
        if s.get(k) is not None and not isinstance(s.get(k), str):
            errs.append(f"{k} חייב להיות טקסט או null")
    for k in ("course", "lecture_title"):
        if is_blank(s.get(k)):
            errs.append(f"חסר {k}")
    if not isinstance(s.get("lecture_num"), int):
        errs.append("lecture_num חייב להיות מספר שלם")
    if not parts:
        errs.append("אין parts")
    ids = [p.get("id") for p in parts if isinstance(p, dict)]
    if len(ids) != len(set(ids)):
        errs.append(f"מזהי חלקים כפולים: {ids}")
    for p in parts:
        pid = p.get("id")
        for k in ("id", "title", "image_file"):
            if is_blank(p.get(k)):
                errs.append(f"חלק {pid}: חסר {k}")
        if is_blank(p.get("story")):
            (warns if legacy else errs).append(f"חלק {pid}: חסר story" + (LEGACY_NOTE if legacy else ""))
        sc = p.get("scene")
        if not isinstance(sc, dict):
            errs.append(f"חלק {pid}: scene צריך להיות אובייקט {{name, description}}")
        elif is_blank(sc.get("name")) or is_blank(sc.get("description")):
            (warns if legacy else errs).append(f"חלק {pid}: scene צריך name ו-description" + (LEGACY_NOTE if legacy else ""))
        for k in ("audio_file", "podcast_script"):
            if p.get(k) is not None and not isinstance(p.get(k), str):
                errs.append(f"חלק {pid}: {k} חייב להיות טקסט או null")
        if not is_blank(p.get("podcast_script")) and s.get("is_legacy") is not True:
            warns.append(f"חלק {pid}: podcast_script נועד רק להרצאות ישנות. בהרצאה חדשה הפרומפט נבנה מהתבנית (פקודת notebooklm)")
        if not isinstance(p.get("zones"), list) or not p.get("zones"):
            errs.append(f"חלק {pid}: אין zones")
        if not isinstance(p.get("anchors"), list) or not p.get("anchors"):
            errs.append(f"חלק {pid}: אין anchors")
        if not isinstance(p.get("reference_images_used", []), list):
            errs.append(f"חלק {pid}: reference_images_used חייב להיות רשימה")
    audio = s.get("audio")
    if not isinstance(audio, dict):
        errs.append("חסר audio {notebooklm_url, audio_file, audio_prompt_he_override}")
    else:
        for k in ("notebooklm_url", "audio_file", "audio_prompt_he_override"):
            if k not in audio:
                errs.append(f"audio: חסר המפתח {k} (מותר null)")
        url = audio.get("notebooklm_url")
        if url and not str(url).startswith("https://notebooklm.google.com/"):
            errs.append("audio.notebooklm_url חייב להתחיל ב-https://notebooklm.google.com/")
    rep.add(6, "מבנה ההרצאה והחלקים (שדות עליונים, scene, story, audio)", errs, warns)

    # 7 sources everywhere
    errs, warns = [], []
    bucket = warns if legacy else errs
    tail = LEGACY_NOTE if legacy else ""
    for part, a in anchors_of(s):
        if is_blank(a.get("fact_source")):
            bucket.append(f"#{a.get('num')}: חסר fact_source{tail}")
        if isinstance(a.get("pearl"), dict) and is_blank(a["pearl"].get("source")):
            bucket.append(f"#{a.get('num')}: חסר pearl.source{tail}")
    rep.add(7, "מקור לכל עובדה ולכל פנינה (שקף או תמלול)", errs, warns)

    # 8 not_encoded schema
    errs = []
    ne = s.get("not_encoded")
    if not isinstance(ne, list):
        errs.append("not_encoded חייב להיות רשימה (מותר ריקה)")
    else:
        for i, e in enumerate(ne, 1):
            for k in ("concept", "detail", "source"):
                if not isinstance(e, dict) or is_blank(e.get(k)):
                    errs.append(f"not_encoded {i}: חסר {k}")
    rep.add(8, "not_encoded במבנה {concept, detail, source}", errs)

    # 9 lexicon_updates schema + collision check
    errs, warns = [], []
    lu = s.get("lexicon_updates")
    if not isinstance(lu, dict):
        errs.append("חסר lexicon_updates {new_core_symbols, rejected_symbols}")
    else:
        existing_bases = {}
        for sid, sym in lex_symbols.items():
            for k in ("base_symbol", "hebrew"):
                if sym.get(k):
                    existing_bases[str(sym[k]).strip().lower()] = sid
        seen = set()
        for i, c in enumerate(lu.get("new_core_symbols") or [], 1):
            if not isinstance(c, dict):
                errs.append(f"new_core_symbols {i}: לא אובייקט")
                continue
            for k in ("id", "concept", "base_symbol"):
                if is_blank(c.get(k)):
                    errs.append(f"new_core_symbols {i}: חסר {k}")
            if c.get("tier") not in (1, 2, 3):
                errs.append(f"new_core_symbols {c.get('id')}: tier חייב להיות 1, 2 או 3")
            if c.get("tier") == 1 and is_blank(c.get("reference_image")):
                errs.append(f"new_core_symbols {c.get('id')}: tier 1 דורש reference_image")
            own = lex_symbols.get(c.get("id")) or {}
            already_written = (c.get("id") in lex_symbols
                               and own.get("first_used") == f"{s.get('course')} הרצאה {s.get('lecture_num')}"
                               and str(own.get("base_symbol", "")).strip().lower() == str(c.get("base_symbol", "")).strip().lower())
            if already_written:
                warns.append(f"new_core_symbols {c.get('id')}: כבר נכתב למילון מההרצאה הזו (lexicon --write)")
            elif c.get("id") in lex_symbols:
                errs.append(f"new_core_symbols {c.get('id')}: המזהה כבר קיים במילון")
            if c.get("id") in seen:
                errs.append(f"new_core_symbols {c.get('id')}: מזהה כפול")
            seen.add(c.get("id"))
            hit = existing_bases.get(str(c.get("base_symbol", "")).strip().lower())
            if hit and hit != c.get("id"):
                errs.append(f"התנגשות ויזואלית: {c.get('base_symbol')!r} כבר משמש את {hit}")
        rejected = lu.get("rejected_symbols") or []
        for i, r in enumerate(rejected, 1):
            for k in ("concept", "idea", "reason"):
                if not isinstance(r, dict) or is_blank(r.get(k)):
                    errs.append(f"rejected_symbols {i}: חסר {k}")
        for part, a in anchors_of(s):
            for r in rejected:
                idea = str(r.get("idea", "")).strip() if isinstance(r, dict) else ""
                if len(idea) > 3 and idea in str(a.get("symbol", "")):
                    warns.append(f"#{a.get('num')}: הסמל מכיל רעיון שנפסל ({idea})")
    rep.add(9, "lexicon_updates: מבנה ובדיקת התנגשות סמלים", errs, warns)

    # 10 load limits per part
    errs, warns = [], []
    for p in parts:
        pid = p.get("id")
        n = len(p.get("anchors") or [])
        if n > MAX_ANCHORS_PER_PART:
            errs.append(f"חלק {pid}: {n} עוגנים, המקסימום {MAX_ANCHORS_PER_PART}. לפצל")
        refs = p.get("reference_images_used") or []
        if len(refs) > MAX_REFERENCES:
            errs.append(f"חלק {pid}: {len(refs)} תמונות ייחוס, המקסימום {MAX_REFERENCES}")
        zids = [z.get("id") for z in p.get("zones") or [] if isinstance(z, dict)]
        if len(zids) != len(set(zids)):
            errs.append(f"חלק {pid}: מזהי אזור כפולים")
        for z in p.get("zones") or []:
            if isinstance(z, dict) and is_blank(z.get("label")):
                errs.append(f"חלק {pid}: לאזור {z.get('id')} אין label")
        used = {a.get("zone") for a in p.get("anchors") or [] if isinstance(a, dict)}
        for z in zids:
            if z not in used:
                warns.append(f"חלק {pid}: האזור {z} לא בשימוש")
    rep.add(10, "עומס הסצנה: עד 12 עוגנים ו-3 תמונות ייחוס לחלק", errs, warns)

    # 11 number_shapes
    errs = []
    for p in parts:
        pnums = {a.get("num") for a in p.get("anchors") or [] if isinstance(a, dict)}
        for i, ns in enumerate(p.get("number_shapes") or [], 1):
            if not isinstance(ns, dict):
                errs.append(f"חלק {p.get('id')} צורת מספר {i}: לא אובייקט")
                continue
            for k in ("digit", "object", "meaning"):
                if is_blank(ns.get(k)):
                    errs.append(f"חלק {p.get('id')} צורת מספר {i}: חסר {k}")
            if ns.get("anchor_num") not in pnums:
                errs.append(f"חלק {p.get('id')} צורת מספר {i}: anchor_num {ns.get('anchor_num')} לא נמצא בחלק הזה")
    rep.add(11, "צורות מספר: digit, object, meaning ועוגן באותו חלק", errs)

    # 12 no directional arrows in Hebrew text
    errs = []
    def scan(label, text):
        if isinstance(text, str) and ARROW_RE.search(text):
            errs.append(f"{label}: חץ כיווני ({ARROW_RE.search(text).group(0)}). להחליף במילת מעבר בעברית")
    for p in parts:
        scan(f"חלק {p.get('id')} story", p.get("story"))
        scan(f"חלק {p.get('id')} title", p.get("title"))
        sc = p.get("scene") if isinstance(p.get("scene"), dict) else {}
        scan(f"חלק {p.get('id')} scene", f"{sc.get('name', '')} {sc.get('description', '')}")
        for z in p.get("zones") or []:
            if isinstance(z, dict):
                scan(f"אזור {z.get('id')}", z.get("label"))
        for a in p.get("anchors") or []:
            if not isinstance(a, dict):
                continue
            t = f"#{a.get('num')}"
            for k in ("hook", "fact", "symbol", "week_label"):
                scan(f"{t} {k}", a.get(k))
            if isinstance(a.get("pearl"), dict):
                scan(f"{t} pearl", a["pearl"].get("text"))
            for at in a.get("attributes") or []:
                if isinstance(at, dict):
                    for k in ("detail", "bridge", "encoded_as"):
                        scan(f"{t} פרט {k}", at.get(k))
    rep.add(12, "אין חצים כיווניים בטקסט העברי", errs)

    # 13 no meta labels in hook
    errs = []
    for part, a in anchors_of(s):
        h = str(a.get("hook") or "")
        m = META_RE.search(h)
        if m:
            errs.append(f"#{a.get('num')}: תווית מטא בקשר ({m.group(0)})")
        if h.strip().startswith("קשר"):
            errs.append(f"#{a.get('num')}: הקשר מתחיל ב'קשר:'. הדף מוסיף את התווית בעצמו")
    rep.add(13, "אין תוויות מטא בשדה hook", errs)


def check_post(ctx, rep):
    s = ctx.scene
    parts = s.get("parts") or []

    # 14 image files exist
    errs = []
    for p in parts:
        f = p.get("image_file")
        if is_blank(f) or not (ctx.base / f).is_file():
            errs.append(f"חלק {p.get('id')}: הקובץ {f} לא נמצא ליד scene.json")
        for r in p.get("reference_images_used") or []:
            if not (ctx.repo / r).is_file():
                errs.append(f"חלק {p.get('id')}: תמונת הייחוס {r} לא נמצאה")
    rep.add(14, "קובצי התמונה קיימים", errs)

    # 15 pins
    errs = []
    for part, a in anchors_of(s):
        pin = a.get("pin")
        t = f"#{a.get('num')}"
        if not isinstance(pin, dict):
            errs.append(f"{t}: אין pin")
            continue
        for k in ("x", "y"):
            v = pin.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0 <= v <= 100):
                errs.append(f"{t}: pin.{k}={v!r} חייב להיות מספר בין 0 ל-100")
        if pin.get("set_by") not in ("ai", "user"):
            errs.append(f"{t}: pin.set_by={pin.get('set_by')!r} חייב להיות ai או user")
    rep.add(15, "סיכות: x,y בין 0 ל-100, set_by הוא ai או user", errs)

    # 16 user pins never overwritten
    errs = []
    snap = ctx.snapshot_path()
    if snap.exists():
        prev = load_json(snap).get("pins", {})
        cur = {str(a.get("num")): a.get("pin") for _, a in anchors_of(s)}
        for num, old in prev.items():
            now = cur.get(num)
            if not isinstance(now, dict) or now.get("set_by") != "user" or \
               round(float(now.get("x", -1)), 2) != round(float(old["x"]), 2) or \
               round(float(now.get("y", -1)), 2) != round(float(old["y"]), 2):
                errs.append(f"#{num}: סיכה שהזזת ידנית ({old['x']},{old['y']}) שונתה ל-{now}")
        note = f"{len(prev)} סיכות ידניות נשמרו"
    else:
        note = "אין עדיין סיכות ידניות"
    rep.add(16, "סיכה עם set_by user לא נדרסת", errs, note=note)

    # 17 tier 1 references exist
    errs = []
    for c in (s.get("lexicon_updates") or {}).get("new_core_symbols") or []:
        if isinstance(c, dict) and c.get("tier") == 1:
            ref = c.get("reference_image")
            if is_blank(ref) or not (ctx.repo / ref).is_file():
                errs.append(f"{c.get('id')}: תמונת הייחוס {ref} לא קיימת")
    rep.add(17, "לכל סמל ליבה חדש בדרגה 1 יש תמונת ייחוס קיימת", errs)


def write_snapshot(ctx):
    pins = {}
    for _, a in anchors_of(ctx.scene):
        p = a.get("pin")
        if isinstance(p, dict) and p.get("set_by") == "user":
            pins[str(a.get("num"))] = {"x": p.get("x"), "y": p.get("y")}
    ctx.state_dir.mkdir(exist_ok=True)
    save_json(ctx.snapshot_path(), {"scene": ctx.scene_path.name, "pins": pins,
                                    "saved_at": _dt.datetime.now().isoformat(timespec="seconds")})


def run_checks(ctx, post):
    rep = Report()
    check_pre(ctx, rep)
    if post:
        check_post(ctx, rep)
    return rep


# ---------------------------------------------------------------- build

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
        ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}


def data_url(path):
    import base64
    mime = MIME.get(path.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def build_html(ctx, out=None, embed=False):
    tpl = TEMPLATE.read_text(encoding="utf-8")
    html_path = ctx.html_path(out)
    if embed:
        html_path = html_path.with_name(html_path.stem + "_עם_מדיה.html")
    data = json.loads(json.dumps(ctx.scene))
    if embed:
        for p in data.get("parts") or []:
            for key, emb in (("image_file", "_embedded_image"), ("audio_file", "_embedded_audio")):
                f = p.get(key)
                if f and (ctx.base / f).is_file():
                    p[emb] = data_url(ctx.base / f)
        af = (data.get("audio") or {}).get("audio_file")
        if af and (ctx.base / af).is_file():
            data["audio"]["_embedded_audio"] = data_url(ctx.base / af)
    if html_path.parent != ctx.base:
        rel = os.path.relpath(ctx.base, html_path.parent)
        for p in data.get("parts") or []:
            if p.get("image_file"):
                p["image_file"] = os.path.join(rel, p["image_file"]).replace(os.sep, "/")
    data["_build"] = {"html_name": html_path.name, "built_at": _dt.datetime.now().isoformat(timespec="seconds"),
                      "builder": "build.py v1"}
    blob = json.dumps(data, ensure_ascii=False, indent=1)
    blob = blob.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    title = f"הרצאה {ctx.scene.get('lecture_num')}: {ctx.scene.get('lecture_title')} | ארמון הזיכרון"
    title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    for marker in ("/*__SCENE_JSON__*/", "__PAGE_TITLE__"):
        if tpl.count(marker) != 1:
            raise SystemExit(f"template.html: הסמן {marker} חייב להופיע פעם אחת בדיוק")
    html = tpl.replace("/*__SCENE_JSON__*/", blob).replace("__PAGE_TITLE__", title)
    html_path.write_text(html, encoding="utf-8")
    return html_path


def cmd_check(a):
    ctx = make_ctx(a)
    rep = run_checks(ctx, a.post)
    rep.print(limit=a.limit)
    if not a.post:
        print("(בדיקות 14-17 רצות עם --post, בדיקות 18-19 רצות בפקודת publish)")
    return 1 if rep.failed else 0


def cmd_build(a):
    ctx = make_ctx(a)
    rep = run_checks(ctx, post=True)
    rep.print(limit=a.limit)
    if rep.failed and not a.force:
        print("\nלא בונה: יש בדיקות שנכשלו. לתקן את scene.json (או --force לבדיקת תצוגה בלבד).")
        return 1
    path = build_html(ctx, a.out)
    if a.embed:
        print(f"נבנה גם קובץ אחוד עם התמונות והשמע בתוכו: {build_html(ctx, a.out, embed=True)}")
    if not rep.failed:
        write_snapshot(ctx)
    print(f"\nנבנה: {path}" + ("  (במצב --force, הבדיקות לא עברו)" if rep.failed else ""))
    return 0


# ---------------------------------------------------------------- merge-pins

def cmd_merge_pins(a):
    ctx = Ctx(a.scene, a.repo, a.lexicon)
    incoming = load_json(a.pins)
    rows = incoming.get("pins") if isinstance(incoming, dict) else incoming
    if not isinstance(rows, list):
        raise SystemExit("קובץ הסיכות חייב להכיל רשימה pins: [{num, x, y, set_by}]")
    if isinstance(incoming, dict) and incoming.get("lecture_num") not in (None, ctx.scene.get("lecture_num")):
        raise SystemExit(f"קובץ הסיכות שייך להרצאה {incoming.get('lecture_num')}, לא ל-{ctx.scene.get('lecture_num')}")
    by_num = {a2.get("num"): a2 for _, a2 in anchors_of(ctx.scene)}
    applied, kept, skipped = [], [], []
    for r in rows:
        num = r.get("num")
        anc = by_num.get(num)
        x, y, sb = r.get("x"), r.get("y"), r.get("set_by")
        if anc is None:
            skipped.append(f"#{num}: אין עוגן כזה")
            continue
        if not all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in (x, y)) or sb not in ("ai", "user"):
            skipped.append(f"#{num}: ערכים לא תקינים {r}")
            continue
        cur = anc.get("pin") if isinstance(anc.get("pin"), dict) else None
        if sb == "ai" and cur and cur.get("set_by") == "user":
            kept.append(num)
            continue
        new = {"x": round(float(x), 1), "y": round(float(y), 1), "set_by": sb}
        if cur != new:
            anc["pin"] = new
            applied.append(num)
    if applied:
        shutil.copy2(ctx.scene_path, str(ctx.scene_path) + ".bak")
        save_json(ctx.scene_path, ctx.scene)
        write_snapshot(ctx)
    print(f"עודכנו {len(applied)} סיכות: {applied}")
    print(f"נשמרו {len(kept)} סיכות ידניות (set_by user) שלא נדרסו: {kept}")
    for s_ in skipped:
        print("דולג:", s_)
    if applied:
        print(f"גיבוי: {ctx.scene_path.name}.bak")
    return 0


# ---------------------------------------------------------------- notebooklm

AUDIO_PROMPT_TEMPLATE = """צרו סקירת אודיו בעברית, באורך של כ-10 דקות, בטון חם ורגוע של שני מנחים.
הנושא: {course}, הרצאה {num}: {title}{part_title}.
פתחו בהקדמה קצרה (עד דקה) שממקמת את הנושא הרפואי של ההרצאה ומסבירה למה הוא חשוב למבחן.
אחר כך עברו על התמונה סיכה אחר סיכה, לפי הסדר מ-{first} עד {last}, בדיוק כפי שמופיע במקור: מה רואים, איך הדמות מתקשרת למושג, העובדה הרפואית והפנינה הקלינית.
כשמופיע חפץ שמייצג מספר, אמרו בטבעיות איזה מספר הוא מייצג ולמה הוא חשוב, כחלק מהסיפור.
אל תסבירו מה זה ארמון זיכרון, ואל תסבירו את השיטה של צורות מספרים. אל תוסיפו עובדות שלא מופיעות במקור.
השאירו את המונחים הרפואיים באנגלית כפי שהם במקור."""


def notebooklm_text(scene, parts=None):
    lines = [f"{scene.get('course')} | הרצאה {scene.get('lecture_num')}: {scene.get('lecture_title')}", ""]
    for p in (parts if parts is not None else scene.get("parts") or []):
        sc = p.get("scene") or {}
        lines.append(f"## {p.get('title')}")
        if sc.get("name") or sc.get("description"):
            lines.append("המקום: " + ". ".join(x for x in (sc.get("name"), sc.get("description")) if x))
        lines.append("")
        if p.get("story"):
            lines += ["הסיפור:", p["story"], ""]
        shapes = {}
        for ns in p.get("number_shapes") or []:
            shapes.setdefault(ns.get("anchor_num"), []).append(ns)
        for a in p.get("anchors") or []:
            lines.append(f"### סיכה {a.get('num')}: {a.get('concept')} ({a.get('week_label')})")
            lines.append(f"הדמות: {a.get('symbol')}")
            for at in a.get("attributes") or []:
                kind = "חפץ ליד הדמות" if at.get("kind") == "prop" else "על הדמות"
                lines.append(f"- {at.get('detail')}: {at.get('encoded_as')} ({kind}). למה: {at.get('bridge')}")
            for ns in shapes.get(a.get("num"), []):
                lines.append(f"- {ns.get('object')} בצורת הספרה {ns.get('digit')}: {ns.get('meaning')}")
            lines.append(f"הקשר לזכירה: {a.get('hook')}")
            lines.append(f"העובדה: {a.get('fact')}")
            pearl = a.get("pearl") or {}
            if pearl.get("text"):
                lines.append(f"פנינה קלינית: {pearl.get('text')}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def audio_prompt(scene, anchors, part=None):
    nums = [a.get("num") for a in anchors if isinstance(a.get("num"), int)]
    return AUDIO_PROMPT_TEMPLATE.format(
        course=scene.get("course"), num=scene.get("lecture_num"), title=scene.get("lecture_title"),
        part_title=f", {part.get('title')}" if part else "",
        first=min(nums) if nums else 1, last=max(nums) if nums else 0)


def cmd_notebooklm(a):
    """Writes one source + prompt for the whole lecture, and one pair per part (one podcast per part).
    The prompt always comes from the template (pin numbers as in the scene), never from podcast_script."""
    ctx = Ctx(a.scene, a.repo, a.lexicon)
    s = ctx.scene
    stem = ctx.default_html_name()[:-5]
    override = (s.get("audio") or {}).get("audio_prompt_he_override")
    jobs = [(stem, None, s.get("parts") or [])]
    for p in s.get("parts") or []:
        jobs.append((f"{stem}_{p.get('id')}", p, [p]))
    for name, part, parts in jobs:
        anchors = [an for pp in parts for an in pp.get("anchors") or []]
        src = ctx.base / f"{name}_notebooklm_source.md"
        src.write_text(notebooklm_text(s, parts), encoding="utf-8")
        prompt = override if override else audio_prompt(s, anchors, part)
        pr = ctx.base / f"{name}_audio_prompt.txt"
        pr.write_text(prompt.strip() + "\n", encoding="utf-8")
        nums = [an.get("num") for an in anchors]
        label = f"חלק {part.get('id')}" if part else "כל ההרצאה"
        rng = f"סיכות {min(nums)}-{max(nums)}" if nums else "אין סיכות"
        print(f"{label} ({rng}): {src.name}, {pr.name}" + ("  (הפרומפט מתוך audio_prompt_he_override)" if override else ""))
    if any(not is_blank(p.get("podcast_script")) for p in s.get("parts") or []):
        print("שימו לב: podcast_script הישן לא משמש כפרומפט. קובצי האודיו הקיימים עלולים להזכיר מספור ישן עד שייוצרו מחדש.")
    return 0


# ---------------------------------------------------------------- lexicon

def cmd_lexicon(a):
    ctx = Ctx(a.scene, a.repo, a.lexicon)
    lex = ctx.lexicon()
    if lex is None:
        raise SystemExit(f"לא נמצא {ctx.lexicon_path}")
    s = ctx.scene
    syms = lex.setdefault("symbols", {})
    course = s.get("course")
    lu = s.get("lexicon_updates") or {}
    added, skipped, courses_added, rej_added = [], [], [], 0
    for c in lu.get("new_core_symbols") or []:
        if c.get("id") in syms:
            skipped.append(c.get("id"))
            continue
        syms[c["id"]] = {"concept": c.get("concept"), "base_symbol": c.get("base_symbol"), "tier": c.get("tier"),
                         "reference_image": c.get("reference_image"), "courses": [course],
                         "first_used": f"{course} הרצאה {s.get('lecture_num')}"}
        added.append(c["id"])
    for _, an in anchors_of(s):
        cid = an.get("core_symbol_id")
        if cid in syms:
            cs = syms[cid].setdefault("courses", [])
            if course not in cs:
                cs.append(course)
                courses_added.append(cid)
    rej = lex.setdefault("rejected_symbols", [])
    for r in lu.get("rejected_symbols") or []:
        key = (r.get("concept"), r.get("idea"))
        if key not in {(x.get("concept"), x.get("idea")) for x in rej}:
            rej.append({"concept": r.get("concept"), "idea": r.get("idea"), "reason": r.get("reason"),
                        "lecture": f"{course} {s.get('lecture_num')}"})
            rej_added += 1
    if not rej:
        lex.pop("rejected_symbols")
    print(f"סמלי ליבה חדשים: {added or 'אין'}")
    if skipped:
        print(f"דולגו (המזהה כבר קיים, לא נדרס): {skipped}")
    print(f"נוסף הקורס {course} לסמלים: {courses_added or 'אין'}")
    print(f"רעיונות שנפסלו שנוספו: {rej_added}")
    if a.write:
        shutil.copy2(ctx.lexicon_path, str(ctx.lexicon_path) + ".bak")
        save_json(ctx.lexicon_path, lex)
        print(f"נכתב: {ctx.lexicon_path} (גיבוי .bak)")
    else:
        print("מצב תצוגה בלבד. להוסיף --write כדי לכתוב למילון.")
    return 0


# ---------------------------------------------------------------- publish

BLOCKED_EXT = {".pdf", ".ppt", ".pptx", ".key", ".doc", ".docx", ".txt", ".srt", ".vtt", ".md",
               ".wav", ".mp3", ".m4a", ".csv"}


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} נכשל:\n{r.stderr.strip()}")
    return r.stdout


def allowlist(ctx, html_path):
    rel = lambda p: os.path.relpath(Path(p).resolve(), ctx.repo).replace(os.sep, "/")
    exact = {rel(ctx.scene_path), rel(html_path), "mind_palace_symbols.json", "gold_examples.json"}
    for p in ctx.scene.get("parts") or []:
        if p.get("image_file"):
            exact.add(rel(ctx.base / p["image_file"]))
    patterns = ["references/*.jpg", "references/*.jpeg", "references/*.webp"]
    return exact, patterns


def cmd_publish(a):
    ctx = make_ctx(a)
    if not (ctx.repo / ".git").exists():
        raise SystemExit(f"{ctx.repo} אינו מאגר git")
    rep = run_checks(ctx, post=True)
    if rep.failed:
        rep.print(limit=a.limit)
        print("\nלא מפרסם: יש בדיקות שנכשלו.")
        return 1
    html_path = ctx.html_path(a.out)
    if not html_path.exists():
        raise SystemExit(f"לא נמצא דף בנוי {html_path}. להריץ build קודם.")
    if not a.dry_run:
        git(ctx.repo, "pull", "--ff-only")
    pre_staged = [x for x in git(ctx.repo, "diff", "--cached", "--name-only", "-z").split("\0") if x]
    if pre_staged:
        print("יש כבר קבצים ב-stage, לא מפרסם כדי לא לצרף אותם בטעות:")
        for x in pre_staged:
            print(f"  {x}")
        return 1
    exact, patterns = allowlist(ctx, html_path)
    status = git(ctx.repo, "status", "--porcelain", "-uall", "-z")
    allowed, blocked = [], []
    for entry in filter(None, status.split("\0")):
        path = entry[3:]
        if "/.mp_state/" in f"/{path}" or path.endswith((".bak", ".tmp")):
            continue
        ext = os.path.splitext(path)[1].lower()
        ok = (path in exact or any(fnmatch.fnmatch(path, pat) for pat in patterns)) and ext not in BLOCKED_EXT
        (allowed if ok else blocked).append(path)
    print("18. בדיקת פרטיות (רשימת היתר):")
    for p in allowed:
        print(f"  + {p}")
    for p in blocked:
        print(f"  - נחסם, לא יעלה: {p}")
    if not allowed:
        print("אין מה לפרסם.")
        return 0
    git(ctx.repo, "add", "--", *allowed)
    print("\n19. סיכום השינויים:")
    print(git(ctx.repo, "diff", "--cached", "--stat"))
    n = sum(1 for _ in anchors_of(ctx.scene))
    print(f"{ctx.scene.get('course')} הרצאה {ctx.scene.get('lecture_num')}: {len(ctx.scene.get('parts') or [])} חלקים, {n} סיכות")
    if a.dry_run:
        git(ctx.repo, "reset", "-q", "--", *allowed)
        print("\nמצב --dry-run: לא בוצע commit ולא push. הקבצים הוצאו מה-stage.")
        return 0
    if not sys.stdin.isatty():
        git(ctx.repo, "reset", "-q", "--", *allowed)
        print("אין מסוף אינטראקטיבי לאישור, לא דוחף.")
        return 1
    ans = input("\nלבצע commit ו-push? להקליד y לאישור: ").strip()
    if ans != "y":
        git(ctx.repo, "reset", "-q", "--", *allowed)
        print("בוטל. שום דבר לא נדחף.")
        return 1
    msg = f"Mind Palace: {ctx.scene.get('course')} lecture {ctx.scene.get('lecture_num')}"
    git(ctx.repo, "commit", "-m", msg)
    git(ctx.repo, "push", "origin", "HEAD")
    print("נדחף. commit:", git(ctx.repo, "rev-parse", "--short", "HEAD").strip())
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Mind Palace builder (scene.json v0.2)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("scene", help="path to scene.json")
        p.add_argument("--repo", help="repo root (default: nearest .git above scene.json)")
        p.add_argument("--lexicon", help="mind_palace_symbols.json (default: <repo>/mind_palace_symbols.json)")
        p.add_argument("--limit", type=int, default=12, help="max messages shown per check")
        return p

    legacy_help = 'הרצאה ישנה: חוסרים בתכונות, מקורות, story ו-scene הופכים לאזהרות. רק כש-scene.json מכיל "is_legacy": true'
    p = common(sub.add_parser("check")); p.add_argument("--post", action="store_true")
    p.add_argument("--legacy", action="store_true", help=legacy_help); p.set_defaults(fn=cmd_check)
    p = common(sub.add_parser("build")); p.add_argument("--out"); p.add_argument("--force", action="store_true")
    p.add_argument("--legacy", action="store_true", help=legacy_help)
    p.add_argument("--embed", action="store_true", help="also write <name>_עם_מדיה.html with images/audio inside")
    p.set_defaults(fn=cmd_build)
    p = common(sub.add_parser("merge-pins")); p.add_argument("pins"); p.set_defaults(fn=cmd_merge_pins)
    p = common(sub.add_parser("notebooklm")); p.set_defaults(fn=cmd_notebooklm)
    p = common(sub.add_parser("lexicon")); p.add_argument("--write", action="store_true"); p.set_defaults(fn=cmd_lexicon)
    p = common(sub.add_parser("publish")); p.add_argument("--out"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--legacy", action="store_true", help=legacy_help)
    p.set_defaults(fn=cmd_publish)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
