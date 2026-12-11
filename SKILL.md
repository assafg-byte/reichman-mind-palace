---
name: generative-mind-palace
description: Build persistent Generative AI Mind Palaces (Method of Loci + recurring symbol lexicon) for medical school courses, producing Nanobanana image prompts, optional generated images with visual QA, interactive HTML study pages with numbered pins, and NotebookLM podcast study notebooks. Use whenever the user asks to create a mind palace, memory palace, mnemonic scene, Nanobanana prompt for studying, or to check/update their symbol dictionary.
---
# Generative Mind Palace

Build visual, spatially anchored medical mnemonics that maintain strict consistency for core recurring medical symbols across all courses while prioritizing rapid, deep exam recall.

## Core Mnemonic Principles (Mandatory Grounding Rule)

- **Strict Lecture-Only Fidelity (ZERO Outside Textbook Additions):** Every medical fact, mechanism, molecule, timeline, and Clinical Pearl in the mind palace, HTML legend, and NotebookLM sources MUST come **strictly** from the user's lecture transcripts, slides, and course glossaries/keyword sheets. NEVER inject outside textbook details, pathways, or molecules (e.g., `cAMP`) that were not taught or shown in the lecture materials.

Every mnemonic symbol — **including symptoms, axes, mechanism steps, and exam details, not just the headline term** — MUST be grounded in at least one valid cognitive bridge (never arbitrary or random props):

1. **Phonetic / Sound-Alike Bridge:** Close rhymes, similar vowels, identical stressed syllables, similar starting/ending sounds, or bilingual English-Hebrew sound-alikes.
2. **Visual / Shape Bridge:** Physical resemblance to letters, numbers, anatomical structures, or everyday objects.
3. **Etymological / Pathophysiological Logic:** Latin/Greek root breakdown, synonyms, or direct cause-and-effect clinical logic.

### Granular Details, Symptoms & Anti-Overload Rule

- **Never stop at the headline term:** Anchor every high-yield symptom, axis, or mechanism step visibly (never scatter random unanchored organs).
- **Attributes First (Max 5 Details per Anchor):** Encode a concept's details primarily as **attributes of the character itself** (what it wears, its colors, what it holds, its pose, its expression, what it is doing). Attributes cost almost no visual load: a soldier in a special shirt is still one anchor. A character may carry **up to 5 details**. If a concept has more than 5, split it into two adjacent anchors.
- **Standalone Props Are the Real Load:** A separate object that stands apart from the character counts as its own visual element. Keep standalone props to a minimum and prefer turning them into attributes. If a scene grows too busy to render clearly, split it into Part A and Part B.
- **Every Attribute Is Checked:** Small attributes are the easiest thing for an image model to drop, so every approved attribute is listed for `Blind Visual Image QA`.

### Core vs. Local Symbol Lexicon & Collision Check

- **Core Symbols (Locked in `mind_palace_symbols.json`):** Recurring cross-course medical entities (hormones, cell types, germ layers, receptors, enzymes, recurring pathologies such as `LH`, `Progesterone`, `hCG`, `Cilia`, `Notochord`). Reuse verbatim across every lecture and course.
- **Local Symbols (Scene-Specific):** One-off lecture props or situational actions do NOT need to bloat the global database.
- **Character Reference Sheets (Tier-1 only):** Only Tier-1 recurring symbols (major hormones, germ layers, key cell types) get ONE reference image (`references/<symbol_id>.jpg` or `.webp`, small and compressed; path saved in the symbol's `reference_image` field). It is made in Stage 5B, never earlier: crop a clean portrait from the first approved scene if the character is clean and unobstructed; if it is layered with lecture-specific props or overlapping background, generate a clean neutral base-identity portrait instead. In later scenes attach at most **3 reference images**, and the prompt must state that the reference fixes **IDENTITY only** (species, face, body, base colors) while this scene's approved attributes (clothes, props, pose) override anything in the reference.
- **Gold Examples (`gold_examples.json`):** Up to **10** characters the user especially liked, each with concept, character, attributes, `bridge_type`, and the user's own reason it worked. Read at the start of every session. They calibrate tone, humor and visual clarity only, never which bridge type to use (the 8 to 10 candidates must still span sound, shape and logic). Add an entry only when the user says so; when the file is full, ask which entry to replace.
- **Visual Collision Check:** Before approving a new Core symbol, audit `mind_palace_symbols.json` so two different recurring medical concepts never share the same character/object (e.g., never assign a lion or bear to two different hormones or drugs).

### Numbers, Days, Lab Values & Dosages (Protocol B — Flexible Number-Shape)

- **Context-Flexible Number-Shape (Not Rigid):** Do NOT lock a digit to one mandatory object across all scenes. Pick whichever physical object best matches both the digit's shape **and** the scene's story (examples of common shapes, freely adaptable to context):
  - `0` = wheel / round cell / ring / hula-hoop
  - `1` = needle / syringe / candle / breadstick / baton
  - `2` = swan / duck
  - `3` = handcuffs / sideways heart / trident
  - `4` = sailboat / inverted chair / folded napkin / flag
  - `5` = hook / seahorse
  - `6` = cherry / whistle / elephant trunk
  - `7` = axe / cliff / scythe
  - `8` = hourglass / glasses / snowman
  - `9` = balloon on a string / magnifying glass
- **Always Explain Numbers to the Student:** Never assume the student knows the Number-Shape system. Every HTML study page MUST include a collapsible Number-Shape legend explaining how the shapes used in that lecture map to their digits, and the NotebookLM podcast source must explicitly explain each number-shape object in context.
- **Long Sequences / Complex Data:** Use **Chunking** (pairs/triplets) + **Major System** or spatial sequencing.
- **Exaggerate & Absurdify:** Use bright colors, oversized props, humor, movement, and multisensory cues.

## Specialized Agent Pipeline (4 Mandatory Roles)

1. **`Mnemonic Association Finder`:**
   - For every new concept **and its key symptoms, axes, and mechanism details**, analyzes close rhymes, similar vowels, starting/ending sounds, synonyms/etymology, and visual/pathophysiological analogies, plus context-appropriate Number-Shape props for days/weeks/numbers, respecting the **Max 5 Details per Anchor** cap (attributes first).
   - **Breadth before choice:** For each new concept, first generate **8 to 10 candidate ideas** spread across all three bridge types (sound, shape, logic), then narrow to the best 2 or 3. Never present only the first idea that came up.
   - **Check `rejected_symbols`** in `mind_palace_symbols.json` and never re-propose an idea the user already rejected for that concept.
2. **`Mnemonic Quality Auditor`:**
   - Independently audits every proposed symbol **and sub-detail/symptom prop** against the Mandatory Grounding Rule and runs a **Visual Collision Check** against existing Core symbols in `mind_palace_symbols.json`.
   - **Coverage Check:** Compares the character against the approved Fact & Detail Sheet (Gate 1). Every detail the user selected must appear as an attribute or prop with its own bridge. Any missing detail is a `FAIL`.
   - **Blind Decode Test:** Reads ONLY the visual description (without the concept name) and tries to guess the concept and each detail. If it cannot decode an item, that item is a `FAIL`. This test filters weak ideas; the user remains the final check.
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

**Pacing rule for the whole workflow:** Work one step at a time. End every gate with a question and WAIT for the user's answer. Never run two gates in one reply and never skip a gate because the answer seems obvious. Getting the design exactly right before any image exists is the goal: fixing a generated image later is far more costly than one more question now.

### Stage 1: Sync Git, Load State & Extract High-Yield Facts

1. **Sync Shared Git Repo First:** Run `git pull` on `origin main` before reading `mind_palace_symbols.json` and `gold_examples.json`. Never invent or replace an existing locked Core symbol.
2. Read the user's lecture notes, recording transcripts, slides, and course glossary (e.g., `glossary_embryology_en.pdf`). If no transcript is found, recommend adding one.
3. Distill into **6 to 12 high-yield exam facts** per scene strictly grounded in the lecture slides/transcripts/glossary (ZERO outside additions), organized clearly by **chronology/weeks** (or natural thematic zones; iconic Israeli landmarks may be used optionally as system/course backdrops when helpful, without forcing rigid inter-lecture routes), with exact day/week timelines, **Clinical Pearls**, and exam traps.
4. Split topics with >12 anchors into Part A and Part B scenes with unmistakable visual zone separation.
5. **Gate 1 — Fact & Detail Sheet:** Present one table grouped by week/zone: each fact, then ALL its testable sub-details found in the lecture materials only (for example timing, location, mechanism, Clinical Pearl, exam trap), each with its source (slide number or transcript). The user approves, cuts or adds facts AND sub-details in this one gate. Any detail the user cuts is recorded as **"not encoded"** in the sheet (never silently dropped). Do not move on until they approve.

### Stage 2: Choose the Scene

1. Propose exactly **3 different scene options**. For each one give:
   - What the place is and what it looks like.
   - How the story moves through it, zone by zone (matching the fact order / weeks).
   - Why it fits this topic (a logical or visual link to the content).
2. **Gate:** Ask the user to pick one, combine them, or ask for new options. Do not choose for them. Do not start on characters until a scene is chosen.

### Stage 3: Characters, One at a Time (with optional Fast Lane)

Go through the approved facts in story order. **Default: ONE character per reply**, then stop and wait.

**Fast Lane (only when the user asks for it):** show a batch of 3 to 4 characters grouped by week or zone. Each character in the batch still gets the full detail below, and the user approves or changes each one by number. Return to one-at-a-time when the user asks.

1. **If the concept already has a Core symbol** in `mind_palace_symbols.json`: show the existing symbol, the attributes it gets in this scene to cover the selected details (with a coverage table), and where it stands in the chosen scene. Ask for a quick confirm. Never replace a locked Core symbol unless the user asks.
2. **If the concept is new:** first run the `Mnemonic Association Finder` and the `Mnemonic Quality Auditor` (only options that PASS are shown). Then give **2 to 3 options**, each with:
   - The bridge, in one line: how it links to the concept (sound, shape, or cause-and-effect logic).
   - A detailed visual description (look, colors, size, pose, action), detailed enough to paste into an image prompt.
   - A **coverage table**: every selected detail, the attribute or prop that encodes it, and its bridge (max 5, attributes first; any Number-Shape explained).
   - Its exact spot in the scene and what it is doing in the story.
   - Any collision risk with an existing Core symbol.
3. **Gate:** The user approves one option, edits it, or asks for new options. When the user rejects an option, save it under `rejected_symbols` in `mind_palace_symbols.json` (concept, rejected idea, the user's reason). Only after approval move to the next character.
4. The user may adjust a concept's selected details here; update the sheet and its "not encoded" list accordingly.
5. Keep a running **"Approved so far"** list at the bottom of each reply (number, character, concept, spot in scene), so nothing gets lost across many turns.

### Stage 4: One Unified Gate — Story + Scene Map + Prompt

In ONE reply, show:
1. **Full Story:** all approved characters joined into one cause-and-effect story in the chosen scene, in fact order.
2. **Scene Map (doubles as the anchor table):** every anchor with its number, character, concept, and position on a 3x3 grid (left / center / right x foreground / middle / background). Up to **2 anchors per cell**, with an explicit sub-position (e.g. left-middle upper/lower, or side-by-side). Note what each faces and touches; check no overlaps and that faces and key attributes stay visible. The Scene Map drives the image prompt ONLY; it is never used for HTML pin coordinates.
3. **Nanobanana Prompt:** built ONLY from the approved descriptions and the Scene Map, listing any reference images attached (max 3, IDENTITY only): **full-bleed edge-to-edge composition with ZERO borders, ZERO margins, ZERO frames, and ZERO poster matting** so the 3D scene fills 100% of the 16:9 canvas; no baked-in pin numbers and no medical labels.

**Gate:** Only an explicit **GO** starts production. Any change goes back only to the relevant character, map line or prompt line, not to a full redo.

### Stage 5: Production

**Step A — Image + Blind Visual Image QA (then STOP):**
1. Generate the image from the approved prompt, attaching up to 3 Tier-1 reference images (IDENTITY only).
2. Run `Blind Visual Image QA` (full-bleed framing, missing props/symptoms, text/number typos) and apply surgical edits if needed.
3. **Gate:** Show the final image and a short QA report (what passed, what was fixed). Wait for the user's approval before Step B.

**Step B — One continuous run after the image is approved:**
1. **NotebookLM Podcast Study Notebook (Preferred Audio Flow):** Create a dedicated Gemini Notebook (`notebooklm:create_notebook`, `NOTEBOOK_CATEGORY_EDU`) for the lecture and populate it via `notebooklm:batch_create_sources` with the complete pin-by-pin Mind Palace walkthrough (strictly faithful to the lecture materials, zero outside additions). Deliver the clickable NotebookLM link plus a ready-to-copy Hebrew Sketchy-style Audio Overview customization prompt (~10 minutes, warm, relaxed, pin-by-pin) that **keeps a brief educational intro framing the medical topic of the lecture** while **strictly forbidding any technical/meta explanation of what a Mind Palace is or how Number-Shape works**.
2. **Single Unified HTML per Lecture + `HTML Pin Placement QA`:** Update/create one unified RTL Hebrew HTML file per lecture in the course subfolder with:
   - `<audio controls>` + manual file-picker fallback (so the user can load the downloaded NotebookLM audio).
   - Direct Drag & Drop for images + one-click **Save Standalone HTML (images + audio embedded as Base64)** button.
   - Built-in collapsible **Number-Shape Legend** explaining the digit shapes used in the scene.
   - Compact clickable numbered pins positioned snugly beside each character, with coordinates measured from the **actual rendered image** (not from the Scene Map) and verified by `HTML Pin Placement QA`, plus a **Hide/Show Pins** toggle and manual image-picker fallback.
   - Decoder legend with week/zone badges, a single clean unified `קשר:` hook label (no meta-labels like phonetic/etymological), medical fact, and **Clinical Pearl**.
   - **Active Recall (Quiz) mode** toggle.
3. **Reference Sheets:** For any Tier-1 symbol that has no reference yet, crop or generate its reference image as described in the lexicon section.
4. **Update Shared Lexicon & Push to Git (Mandatory Every Session):** Save newly approved **Core** recurring symbols (with any new reference images) into `mind_palace_symbols.json`, and any gold examples the user approved into `gold_examples.json`. Commit the HTML **together with its image file** so the page works when opened from the repo. Run `git pull`, then `git add`, `git commit`, and `git push` to `origin main`.
5. **Final report:** NotebookLM link + audio prompt, HTML file path, pin QA result, new Core symbols and reference images added, and the commit id. End with one line: "Any character from this scene worth adding to gold_examples.json?" If any part of Step B failed, say which one and fix only that part.

## Gotchas

- Never inject outside medical/textbook facts, molecules, or mechanisms that do not appear in the lecture transcripts, slides, or course glossary/keyword sheets.
- Never run two approval gates in one reply, and never generate an image before the Stage 4 **GO**.
- Never allow borders, white margins, picture frames, or vignette matting around generated images; always enforce full-bleed edge-to-edge 16:9 scenes.
- Never use robotic local TTS (`edge-tts`) for podcasts; always use the NotebookLM Study Notebook flow so the user gets natural, warm, conversational Hebrew audio (with a brief medical intro and zero meta-talk about Mind Palace / Number-Shape technique).
- Never put >12 independent visual anchors in one prompt, and never put >5 details on one anchor; encode details as attributes of the character before adding standalone props; split instead.
- Never present a character before Gate 1 (Fact & Detail Sheet) is approved, and never skip the Coverage Check or the Blind Decode Test.
- Never bake numbered circles into the Nanobanana image if an HTML pin overlay is planned.
- Never scatter random organs or unanchored props for symptoms; every symptom or mechanism detail needs a grounded hook.
- Never lock a Number-Shape digit rigidly to a single object across all scenes—pick the shape-resembling object that fits the story best and explain it.
- Never skip `Blind Visual Image QA` on generated images (watch for borders/frames, typos like `13-38` instead of `12-32`, or dropped symptom props).
- Never place HTML pins over a character's face or Number-Shape props, and never let them drift into empty background margins; run `HTML Pin Placement QA` and provide a Hide/Show Pins toggle.
- Never use directional Unicode arrows (`->`, `<-`) inside Hebrew RTL text in HTML or chat because bidirectional rendering flips them; use Hebrew transition words instead.
- Always check `mind_palace_symbols.json` before proposing a symbol for any recurring Core entity.
- Never generate reference images before Stage 5B, never attach more than 3 per scene, and never let a reference override the scene's approved attributes.
- Never take HTML pin coordinates from the Scene Map; measure them from the rendered image.
