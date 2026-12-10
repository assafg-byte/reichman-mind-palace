---
name: generative-mind-palace
description: Build persistent Generative AI Mind Palaces (Method of Loci + recurring symbol lexicon) for medical school courses, producing image generation prompts, optional generated images with visual QA, interactive HTML study pages with numbered pins, and two-speaker podcast walkthroughs. Use whenever the user asks to create a mind palace, memory palace, mnemonic scene, image prompt for studying, or to check/update their symbol dictionary.
---
# Generative Mind Palace

Build visual, spatially anchored medical mnemonics that maintain strict symbol consistency across all courses and prioritize active recall.

## When to Use

- The user wants to turn a lecture, slide deck, summary, or medical topic into a Mind Palace image, interactive HTML decoder, and optional audio podcast walkthrough.
- The user asks to check, add, or update symbols in their persistent lexicon.
- The user asks to map a new real-world route or landmark for a course.

## Workspace Structure

- Keep `mind_palace_symbols.json` (recurring symbol lexicon) and `routes.json` (spatial routes) in the base Mind Palace folder.
- Organize generated scenes, audio files, and HTML pages inside subfolders per course (for example, `embryology/`, `pharmacology/`).

## Workflow

Execute this pipeline in sequential stages so each stage stays focused and avoids hallucinating or dropping details.

### Stage 1: Load State & Extract High-Yield Facts

1. **Sync & Load Shared State First:** Always sync from the online Git repository at the start of every session (`git pull`, or fetch the latest `mind_palace_symbols.json` and `routes.json` directly from the remote Git repo—never rely on a stale local copy). Read `mind_palace_symbols.json` and `routes.json` first, and never invent or replace an existing symbol.
2. Read the user's lecture notes, recording transcripts, slides, or summary from the course folder or chat. If the agent detects that no lecture recording transcript is available (for example, only slides are provided), proactively recommend using or adding a recording transcript so spoken exam emphases and clinical pearls are not missed.
3. Distill the material into **6 to 12 high-yield exam facts**, highlighting the **Clinical Pearl** and classic exam patterns (avoiding dry buzzword-only lists).
4. If the topic has more than 12 distinct facts, propose splitting it into Part A and Part B scenes (or bundling 2 to 3 tightly linked facts onto a single visual anchor) because image models drop or distort elements beyond ~12 anchors.

### Stage 2: Story, Route & Symbol Mapping (Explicit Gate)

1. **Spatial Format & Mechanism Story:** Decide whether a real-world route from `routes.json` or a dedicated thematic arena fits better. Build **one cohesive cause-and-effect story** showing the mechanism, not isolated symbols.
2. **Phonetic Wordplay & Symbol Check:**
   - Check every core medical concept against `mind_palace_symbols.json` and reuse existing `base_symbol` tokens verbatim (adapting only `state` or action).
   - For new concepts, propose exaggerated visual symbols using phonetic sound-alikes or vivid metaphors (for example, `RET = rat`, `Parathyroid = parachute`, `Platelets = plates`) rather than generic anatomical drawings or text labels.
3. **Explicit Gate:** Present the short story, high-yield fact list, and symbol mapping concisely. **Do not generate any image until the user explicitly confirms** (for example, "GO" or "תיצור").

### Stage 3: Prompt Engineering, Surgical QA, Interactive HTML & Podcast

1. **Image Prompt (Minimal Text / Show, Don't Label):**
   - Keep the image **completely free of baked-in numbers** so digits never duplicate or distort (pins are overlaid in HTML).
   - **Minimize text in the image** so active recall is preserved and spelling errors are avoided: omit medical term labels on objects; include only short high-yield numbers, thresholds, or key acronyms (such as `70d`, `MII`, `>=7`, `IVIG`) when they directly aid memory.
   - Anchor each symbol to a clear spatial position so nothing gets merged.
2. **Image Generation & Surgical QA:**
   - Generate the image (or hand over the prompt if the user generates it externally) and inspect it visually against every approved item and clinical pearl.
   - When the user requests fixes, edit **only** what was requested on the existing image, preserving composition, style, and approved symbols.
3. **Podcast Audio Walkthrough (Optional, Two-Speaker):**
   - If audio/TTS tools are available, generate a natural two-speaker NotebookLM-style study podcast in the user's preferred language incorporating the English medical terminology.
   - Walk through the scene pin-by-pin (`1` to `N`), connecting each visual symbol and recurring lexicon anchor to its medical concept and **Clinical Pearl**.
   - Keep each segment under ~650 words (~4 to 5 minutes).
4. **Interactive HTML:** Build a clean, responsive HTML file in the course subfolder with:
   - An embedded `<audio controls>` player bar for the podcast file (plus a manual file-picker fallback).
   - Accurate clickable numbered pins (`1`, `2`, `3`...) overlaid on the scene image (plus a manual image-picker fallback).
   - A decoder legend underneath mapping each number to its recurring symbol, medical fact, and **Clinical Pearl**.
   - An **Active Recall (Quiz) mode** toggle that blurs/hides explanations until clicked.
5. **Update Shared Lexicon & Push to Git (Mandatory Every Session):** At the end of **every session**, update `mind_palace_symbols.json` with all newly approved concepts, `base_symbol` tokens, states, and course tags. Treat the initial `mind_palace_symbols.json` strictly as a starter template for a **shared visual language** across all courses and students—updating it every session ensures everyone uses the exact same symbols consistently across courses. When Git tools are available, automatically stage (`git add`), commit (`git commit`), and push (`git push`) the updated `mind_palace_symbols.json` to `origin main` without waiting to be reminded. If your environment cannot write to local files or push directly, output the updated JSON entries (or full `mind_palace_symbols.json`) at the end of the session so they can be saved and pushed back to the repository.

## Gotchas

- Always sync and read the latest `mind_palace_symbols.json` from the online Git repository at the start of every session (`git pull` or fetching from remote) rather than relying on a stale local copy.
- Never end a session without updating `mind_palace_symbols.json` (or providing the updated JSON entries when file-write access is unavailable); the shared lexicon must grow consistently across every session and course.
- Never put >12 independent visual anchors in one prompt; split the scene instead.
- Never spoil active recall by printing full medical term labels over every visual symbol.
- Never bake numbered circles into the generated image if an HTML pin overlay is planned.
- Never use directional Unicode arrows (`->`, `<-`, right/left arrows) inside Hebrew RTL text in HTML or chat because bidirectional rendering flips them; use clear transition words (e.g., "הופך ל-", "ואז", "מוביל ל-") instead.
- Always check `mind_palace_symbols.json` before proposing a symbol for any recurring entity.
