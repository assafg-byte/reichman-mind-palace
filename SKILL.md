---
name: generative-mind-palace
description: Build persistent Generative AI Mind Palaces (Method of Loci + recurring symbol lexicon) for medical school courses, producing Nanobanana image prompts, optional generated images with visual QA, interactive HTML study pages with numbered pins, and NotebookLM-style podcast walkthroughs. Use whenever the user asks to create a mind palace, memory palace, mnemonic scene, Nanobanana prompt for studying, or to check/update their symbol dictionary.
---
# Generative Mind Palace

Build visual, spatially anchored medical mnemonics that maintain strict consistency for core recurring medical symbols across all courses while prioritizing rapid, deep exam recall.

## Core Mnemonic Principles (Mandatory Grounding Rule)

Every mnemonic symbol — **including symptoms, axes, mechanism steps, and exam details, not just the headline term** — MUST be grounded in at least one valid cognitive bridge (never arbitrary or random props):
1. **Phonetic / Sound-Alike Bridge:** Close rhymes, similar vowels, identical stressed syllables, similar starting/ending sounds, or bilingual English-Hebrew sound-alikes.
2. **Visual / Shape Bridge:** Physical resemblance to letters, numbers, anatomical structures, or everyday objects.
3. **Etymological / Pathophysiological Logic:** Latin/Greek root breakdown, synonyms, or direct cause-and-effect clinical logic.

### Granular Details, Symptoms & Anti-Overload Rule
- **Never stop at the headline term:** Anchor every high-yield symptom, axis, or mechanism step visibly (never scatter random unanchored organs).
- **Anti-Overload Cap (Max 3 Sub-Props per Anchor):** Never cram >3 independent Number-Shape or symptom props onto a single character/anchor. If a concept has more than 3 sub-details, split it into two adjacent anchors so every detail stays visually legible and memorable.

### Core vs. Local Symbol Lexicon & Collision Check
- **Core Symbols (Locked in `mind_palace_symbols.json`):** Recurring cross-course medical entities (hormones, cell types, germ layers, receptors, enzymes, recurring pathologies such as `LH`, `Progesterone`, `hCG`, `Cilia`, `Notochord`). Reuse verbatim across every lecture and course.
- **Local Symbols (Scene-Specific):** One-off lecture props or situational actions do NOT need to bloat the global database.
- **Visual Collision Check:** Before approving a new Core symbol, audit `mind_palace_symbols.json` so two different recurring medical concepts never share the same character/object (e.g., never assign a lion or bear to two different hormones or drugs).

### Numbers, Days, Lab Values & Dosages (Protocol B — Flexible Number-Shape)
- **Context-Flexible Number-Shape (Not Rigid):** Do NOT lock a digit to one mandatory object across all scenes. Pick whichever physical object best matches both the digit's shape **and** the scene's story (examples of common shapes, freely adaptable to context):
  - `0` = wheel / round cell / ring
  - `1` = needle / syringe / candle / stick
  - `2` = swan / duck
  - `3` = handcuffs / sideways heart / trident
  - `4` = sailboat / inverted chair / flag
  - `5` = hook / seahorse
  - `6` = whistle / elephant trunk / cherry
  - `7` = axe / cliff / scythe
  - `8` = hourglass / glasses / snowman
  - `9` = balloon on a string / magnifying glass
- **Always Explain Numbers to the Student:** Never assume the student knows the Number-Shape system. Every HTML study page MUST include a collapsible Number-Shape legend explaining how the shapes used in that lecture map to their digits, and the podcast script must explicitly explain each number-shape object in context.
- **Long Sequences / Complex Data:** Use **Chunking** (pairs/triplets) + **Major System** or spatial sequencing.
- **Exaggerate & Absurdify:** Use bright colors, oversized props, humor, movement, and multisensory cues.

## Specialized Agent Pipeline (4 Mandatory Roles)

1. **`Mnemonic Association Finder`:**
   - For every new concept **and its key symptoms, axes, and mechanism details**, analyzes close rhymes, similar vowels, starting/ending sounds, synonyms/etymology, and visual/pathophysiological analogies, plus context-appropriate Number-Shape props for days/weeks/numbers, respecting the **Max 3 Sub-Props per Anchor** cap.
2. **`Mnemonic Quality Auditor`:**
   - Independently audits every proposed symbol **and sub-detail/symptom prop** against the Mandatory Grounding Rule and runs a **Visual Collision Check** against existing Core symbols in `mind_palace_symbols.json`.
   - If a symbol lacks a clear Phonetic, Visual/Shape, or Etymological/Pathophysiological bridge, looks like random organ clutter, or collides with an existing Core symbol, it **rejects (`FAIL`)** the item and forces a replacement until every item passes (`PASS`).
3. **`Blind Visual Image QA`:**
   - Immediately after image generation, inspects the actual rendered image to verify:
     1. **Full-Bleed Edge-to-Edge Composition:** Zero white/colored borders, zero margins, zero vignette frames, zero poster borders — the 3D scene fills 100% of the canvas edge-to-edge.
     2. Every approved character, symptom prop, and Number-Shape object actually rendered clearly (nothing dropped by the image model).
     3. Zero text/number hallucinations or typos inside the image (e.g., `13-38` instead of `12-32`).
     4. If anything is missing, misspelled, or framed with borders, run a surgical `image_gen` edit (`image_references`) before proceeding.
4. **`HTML Pin Placement QA`:**
   - Inspects the generated HTML + image overlay (`x, y` coordinates against the illustration) to guarantee two constraints simultaneously:
     1. **No occlusion:** Pins never cover faces, key visual details, or Number-Shape props.
     2. **No drifting:** Pins never float far away in empty background margins; each pin sits snugly right beside its target character/prop.

## Workspace Paths

- Shared Git repository (primary synced lexicon & HTML pages): `/Users/assafgecht/Library/Mobile Documents/com~apple~CloudDocs/לימודי רפואה/אמבריולוגיה/generative-mind-palace/` (`https://github.com/assafg-byte/reichman-mind-palace.git`)
- Local archive / personal scenes folder: `/Users/assafgecht/Library/Mobile Documents/com~apple~CloudDocs/לימודי רפואה/generative ai mind palace/`
- Symbol lexicon: `mind_palace_symbols.json`
- Generated scenes, audio files, and HTML pages: organize inside subfolders per course (e.g., Embryology subfolder).

## Workflow

### Stage 1: Sync Git, Load State & Extract High-Yield Facts

1. **Sync Shared Git Repo First:** Run `git pull` on `origin main` before reading `mind_palace_symbols.json`. Never invent or replace an existing locked Core symbol.
2. Read the user's lecture notes, recording transcripts, slides, and course glossary (e.g., `glossary_embryology_en.pdf`). If no transcript is found, recommend adding one.
3. Distill into **6 to 12 high-yield exam facts** per scene, organized clearly by **chronology/weeks** (or natural thematic zones; iconic Israeli landmarks may be used optionally as system/course backdrops when helpful, without forcing rigid inter-lecture routes), with exact day/week timelines, **Clinical Pearls**, and exam traps.
4. Split topics with >12 anchors into Part A and Part B scenes with unmistakable visual zone separation.

### Stage 2: Story, Cognitive Bridges & Quality Auditor Gate

1. **Bridge Discovery (`Mnemonic Association Finder`):** Reuse all matching Core `base_symbol` tokens from `mind_palace_symbols.json` verbatim. Build every new character **and its key symptoms/mechanism details** via Phonetic/Sound-Alike, Visual/Shape, or Etymological bridges, pick context-fitting **Number-Shape** props, and enforce the **Max 3 Sub-Props per Anchor** cap.
2. **Quality-Control & Collision Audit (`Mnemonic Quality Auditor`):** Run a subagent to verify every new symbol and symptom/detail prop satisfies at least one valid cognitive bridge and has zero visual collisions with existing Core symbols; reject (`FAIL`) and replace any arbitrary association or random organ clutter.
3. **Explicit Gate:** Present the concise story, week/zone breakdown, and audited symbol mapping (including symptom/detail hooks) in Hebrew (with LTR English medical terms). **Do not generate any image until the user explicitly confirms** (e.g., `"GO"`).

### Stage 3: Atomic One-Shot `GO` Flow (Image -> Blind QA -> HTML & Pins -> Podcast -> Git)

Once the user approves (`GO`), execute the entire production chain smoothly in one cohesive pass:
1. **Nanobanana Prompt & Image Generation:** Always enforce **full-bleed edge-to-edge composition with ZERO borders, ZERO margins, ZERO frames, and ZERO poster matting** so the 3D scene fills 100% of the 16:9 canvas. Keep images free of baked-in pin numbers and medical labels; rely on visual hooks and context-fitting Number-Shape props.
2. **Blind Visual Image QA:** Inspect the rendered image for full-bleed framing (no borders/margins), missing props/symptoms, and text/number typos; apply surgical edits immediately if needed.
3. **Deep-Teaching Podcast & Scripts (Hebrew + English Terms):** Write two-host NotebookLM-style scripts in Hebrew (with natural English medical terms) teaching mechanisms, timelines, Clinical Pearls, cognitive bridges, and Number-Shape explanations; generate WAV audio via `text_to_speech:generate_speech` (`language_code: "he-IL"`, <~650 words/segment) and embed full copyable scripts in the HTML.
4. **Single Unified HTML per Lecture + `HTML Pin Placement QA`:** Update/create one unified RTL Hebrew HTML file per lecture in the course subfolder with:
   - `<audio controls>` + manual file-picker fallback.
   - Built-in collapsible **Number-Shape Legend** explaining the digit shapes used in the scene.
   - Compact clickable numbered pins positioned snugly beside each character (verified by `HTML Pin Placement QA`), plus a **Hide/Show Pins** toggle and manual image-picker fallback.
   - Decoder legend with week badges, a single clean unified hook label (no meta-labels like phonetic/etymological), medical fact, and **Clinical Pearl**.
   - **Active Recall (Quiz) mode** toggle + collapsible **full podcast script** with one-click copy button.
5. **Update Shared Lexicon & Push to Git (Mandatory Every Session):** Save newly approved **Core** recurring symbols into `mind_palace_symbols.json` and run `git add`, `git commit`, and `git push` to `origin main`.

## Gotchas

- Never allow borders, white margins, picture frames, or vignette matting around generated images; always enforce full-bleed edge-to-edge 16:9 scenes.
- Never put >12 independent visual anchors in one prompt, and never put >3 sub-props on one anchor; split instead.
- Never bake numbered circles into the Nanobanana image if an HTML pin overlay is planned.
- Never scatter random organs or unanchored props for symptoms; every symptom or mechanism detail needs a grounded hook.
- Never lock a Number-Shape digit rigidly to a single object across all scenes—pick the shape-resembling object that fits the story best and explain it.
- Never skip `Blind Visual Image QA` on generated images (watch for borders/frames, typos like `13-38` instead of `12-32`, or dropped symptom props).
- Never place HTML pins over a character's face or Number-Shape props, and never let them drift into empty background margins; run `HTML Pin Placement QA` and provide a Hide/Show Pins toggle.
- Never use directional Unicode arrows (`->`, `<-`) inside Hebrew RTL text in HTML or chat because bidirectional rendering flips them; use Hebrew transition words instead.
- Always check `mind_palace_symbols.json` before proposing a symbol for any recurring Core entity.
