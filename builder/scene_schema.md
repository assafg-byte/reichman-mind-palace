# scene.json: the contract between Gemini and the builder (v0.3)

Gemini writes this file after GO is approved, and adds `pin` values once the image exists.
`builder/build.py` reads it with the images and builds the HTML page, the NotebookLM source and audio prompt, and the lexicon update.
Field names are English. Text values are Hebrew, with English medical terms inside sentences.
The full working example is `builder/scene_example.json`.

## What changed

- v0.3: optional `lecture_subtitle`, `intro_note`, `is_legacy`, `parts[].audio_file`, `parts[].podcast_script`.
- v0.2: `story` moved into each part, attributes have `kind`, `not_encoded` entries are `{concept, detail, source}`, new core symbols use `base_symbol`, `audio` has `audio_file`, the override is `audio_prompt_he_override`.
- Files that still say `"schema_version": "0.2"` pass with a warning.

## Top level

| Field | Required | Notes |
|---|---|---|
| `schema_version` | yes | `"0.3"` |
| `course`, `lecture_title` | yes | text |
| `lecture_num` | yes | whole number |
| `lecture_subtitle` | no | text or null, shown in the header badge |
| `intro_note` | no | text or null, the box under the title (for example a counting rule) |
| `is_legacy` | no | `true` only for a lecture converted from an old page. Needed for `--legacy` |
| `parts` | yes | list, see below |
| `not_encoded` | yes | list of `{concept, detail, source}`, may be empty |
| `lexicon_updates` | yes | `{new_core_symbols: [{id, concept, tier, reference_image, base_symbol}], rejected_symbols: [{concept, idea, reason}]}` |
| `audio` | yes | `{notebooklm_url, audio_file, audio_prompt_he_override}`, each may be null |

## One part

| Field | Required | Notes |
|---|---|---|
| `id`, `title`, `image_file` | yes | `image_file` sits next to scene.json |
| `scene` | yes | `{name, description}` |
| `story` | yes | the full scene story, in fact order |
| `zones` | yes | `[{id, label}]` |
| `anchors` | yes | list, see below |
| `number_shapes` | no | `[{digit, object, meaning, anchor_num}]`, the anchor must be in this part |
| `reference_images_used` | no | paths under `references/` |
| `audio_file` | no | this part's podcast. When null, the page falls back to `audio.audio_file` |
| `podcast_script` | no | old script, kept for reference in legacy lectures only. New lectures get their audio prompt from the `notebooklm` command, never from this field |

## One anchor (one character)

```json
{
  "num": 1,
  "zone": "w1",
  "week_label": "שבוע 1 (יום 3)",
  "concept": "Morula + Compaction",
  "core_symbol_id": null,
  "symbol": "מורה-פטל סגולה במכבש קומפקטי",
  "attributes": [
    { "kind": "attribute", "detail": "יום 3", "encoded_as": "אזיקים בצורת 3", "bridge": "צורת המספר 3", "source": "שקף 6" }
  ],
  "hook": "Morula מהשורש Morus (פטל), Compaction כמכבש קומפקטי",
  "fact": "ביום 3 להפריה נוצרת המורולה.",
  "fact_source": "שקף 6",
  "pearl": { "text": "ללא Compaction לא תיווצר מסת תאים פנימית.", "source": "תמלול" },
  "pin": { "x": 10, "y": 20, "set_by": "ai" }
}
```

- `num` runs 1..N across the whole lecture, so part B continues where part A stopped.
- `kind` is `attribute` (on the character) or `prop` (an object next to it). At most 5 per anchor.
- `pin.set_by` is `ai` (placed by Gemini, measured from the image) or `user` (Assaf dragged it in edit mode).

## The 19 checks

Before the build (`check`): 1 required anchor fields, 2 numbering 1..N, 3 attributes (max 5, source and bridge), 4 zone exists, 5 core symbol exists, 6 lecture and part structure, 7 sources for facts and pearls, 8 not_encoded shape, 9 lexicon updates and symbol collisions, 10 scene load (max 12 anchors, 3 reference images per part), 11 number shapes, 12 no direction arrows in Hebrew text, 13 no meta labels in hooks.

After the image (`check --post`, and always in `build`): 14 image files exist, 15 pins valid, 16 a `user` pin is never overwritten, 17 tier 1 new symbols have a reference image.

At publish: 18 privacy allowlist before `git add` (scene images, `references/*.jpg|webp`, the built page, scene.json, `mind_palace_symbols.json`, `gold_examples.json`; never slides, PDFs or transcripts), 19 a diff summary, then push only after an exact `y`.

## Legacy lectures (`--legacy`)

`check`, `build` and `publish` take `--legacy`, and it works only when the file says `"is_legacy": true`.
It turns only these missing fields into warnings: attributes, `fact_source`, `pearl.source`, `story`, `scene.name` and `scene.description`.
Every other check stays strict.

## Audio

`notebooklm` writes a source and an audio prompt for the whole lecture, plus one pair per part (one podcast per part).
The prompt names the part's real pin range (for example 12 to 23), so a new podcast matches the page.
`audio.audio_prompt_he_override`, when set, replaces the template prompt.

## Pin edit mode

- In edit mode each pin shows its number and character name. Dragging or the arrow keys move it and mark it `user`.
- Export pins downloads a pins file, and `build.py merge-pins` writes it back into scene.json.
- `merge-pins` never lets an `ai` pin overwrite a `user` pin.
