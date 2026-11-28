# Changelog

All notable changes to **ReelCraft** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/).

---

## [2.2.0] - 2026-11-28

### Added
- **Acoustic Music Catalog & Mood Matcher (`music_catalog.py`)**:
  - Added 8kHz mono fast acoustic profiler measuring `mean_db`, `sub_bass_ratio`, `percussive_flux`, `second_half_surge_db` (catches tracks with calm intros that turn into EDM/heavy beats in the second half), `has_natural_tail`, `natural_end_sec`, `estimated_bpm`, and deterministic mood classification (`poetic_calm`, `acoustic_folk`, `epic_cinematic`, `energetic_beat`).
  - Added `--query-mood`, `--target-duration`, and `--exclude` ranking that prioritizes tracks whose natural resolving chord aligns with the target edit length.
- **Pre-Render Preflight Quality Gate (`--preflight`)**:
  - Added `preflight_check_edition()` in `music_catalog.py` and `--preflight` CLI flag in `cinematic_render_engine.py` to detect head/tail focus hunting (`4x4` top-quartile Laplacian ratio), low dialogue levels, mid-sentence speech cuts, cross-topic face-over-scenery `fade` ghosting, uniform slideshow cadence, and BGM mood/surge mismatches before running expensive 4K renders.
- **Multimodal Video Critic with Anti-Hallucination Verification (`video_critic.py` & `--review`)**:
  - Added zero-dependency Gemini Files API client (`urllib.request` with `x-goog-api-key` header) supporting resumable upload, `ACTIVE` state polling, structured JSON director review across 6 audiovisual dimensions, and guaranteed `finally` cloud file deletion.
  - Added `verify_critic_issues()` local deterministic verification pass that checks configured `caption_y_ratio` / `bar_h` safe zones against spatial hallucinations, scans `0.35s` sharpness windows around reported blur timestamps, and measures `0.2s` dB curves around reported audio cuts, writing `tmp/review_<stem>.json` and `tmp/review_<stem>.md`.
  - Added `--review` flag to `cinematic_render_engine.py` (`Preview -> Dual Critic & Verify -> 4K` workflow).
- **Zero-Dependency `.env` Config & Multi-Model Fallback**:
  - Added `.env.example` template, `.gitignore` secret protection for `.env*`, and `resolve_gemini_api_key()` auto-loader across all CLI entrypoints.
  - Upgraded default VLM model to evergreen `gemini-flash-latest` with automatic 404/429/503 fallback across `FALLBACK_VLM_MODELS` (`gemini-flash-lite-latest`, `gemini-pro-latest`, `gemini-3.8-flash`, `gemini-3.7-flash`, `gemini-3.5-flash`).

### Changed
- **Compact `5Mbps` Fast Preview Encoding**:
  - Lowered `--preview` H.264 bitrate from `12M` to `5M` in `cinematic_render_engine.py`, reducing preview file sizes by ~60% (~20–35 MB) for faster cloud review uploads while preserving visual and text clarity.
- **Cleaner Cross-Topic Transitions in `theme_slot_curator.py`**:
  - Default `slot_transition` is now `"none"` (clean hard cut across slots unless `"fade"` or `"fadeblack"` is explicitly specified), and transitions into or out of `[ACT]` / `[AUD]` clips automatically hard-cut to prevent semi-transparent subject ghosting over scenery.

---

## [2.1.0] - 2026-11-28

### Added
- **Theme-Driven Inventory-Aware Slot Curation (`theme_slot_curator.py` & `--theme`)**:
  - Added `--recall-pool` multi-lane high-recall extraction in `auto_highlight_edit.py` that separates outer-20% border camera shake (`camera_jerk`) from inner-60% foreground activity (`foreground_activity`), uses 4×4 top-quartile sharpness to protect shallow-DOF subjects, removes low-saturation penalties for misty/rainy/snow footage, masks `0.5s` start/stop button noise, and detects wind-resistant 4Hz acoustic prominence peaks (`[STAB]` / `[ACT]` / `[AUD]`).
  - Added activation thresholds so static silent footage falls back to `scenic_stable` without false-positive `[ACT]` / `[AUD]` badges.
  - Added deterministic `candidate_id` (`1..N`) and top-level `contact_sheets` manifest to Stage 1A JSON output.
  - Added `theme_slot_curator.py`: zero-dependency Gemini Vision REST client (`urllib.request` with `x-goog-api-key` HTTP header), supporting single-pass (`<= 4` sheets) and two-pass map-reduce (`> 4` sheets) inventory-aware slot synthesis, outputting `tmp/curated_<theme_id>.json` and immediately runnable `projects/<theme_id>_draft.py`.
  - Added rendering safety guards in `theme_slot_curator.py`: `recommend_ambient` normalization (`<=0` → `mute=True`, `1<x<=100` → `/100`, clamped `[0.05, 1.0]`), timeline safe-zone caption deferral/suppression for intro/outro overlays, dynamic `cap_dur` clamping, deterministic `trans` mapping, safe `theme_id` slugification, non-draft overwrite protection, and fail-fast `GEMINI_API_KEY` preflight checks.
  - Added `--format {auto,landscape,reel}` auto-orientation detection for Stage 1A and Stage 1B (default soft target durations: `70s` landscape / `32s` reel).
- **Automated Test Suite (`tests/`)**:
  - Added 19 `unittest` unit & integration tests across `tests/test_recall_scoring.py` and `tests/test_theme_slot_curator.py`.
- **Design & Planning Docs**:
  - Added `docs/ideas/theme-driven-slot-curation.idea.md`, `docs/specs/theme-driven-slot-curation.spec.md`, and `docs/plans/theme-driven-slot-curation.plan.md`.

### Changed
- **Unified `tmp/` Intermediate Artifact Directory**:
  - Default paths for Stage 1A JSON (`tmp/phase1_analysis.json`), Stage 1B curated JSON (`tmp/curated_<theme_id>.json`), and auto-generated contact sheets (`tmp/contact_sheets_<theme_id>`) now live under `tmp/` (ignored by `.gitignore`) to keep the repository root clean.
- **Documentation**:
  - Updated `README.md` and `docs/01-workflow-and-curation.md` to reflect the v2.0 filmstrip scoring formula, `--recall-pool`, and `--theme` slot curation workflow.

### Fixed
- **FFmpeg 9.0 Odd-Height Contact Sheet Padding Error**: Changed horizontal filmstrip sub-tile height from `240x135` to even `240x136` to prevent `pad` filter failure on `yuv420p` SDR inputs under FFmpeg 9.0+.
- **9:16 Vertical Filmstrip Header Overflow**: Added compact `<= 46`-character header formatting for `484px`-wide vertical tiles so `[STAB]`/`[ACT]`/`[AUD]` badges never clip past the right edge.
- **Stale Contact Sheet Cleanup**: `generate_contact_sheets()` now clears pre-existing `contact_sheet_*.jpg` files in the target directory before writing new sheets.

---

## [2.0.0] - 2026-11-27

### Added
- **Filmstrip 3-Frame Contact Sheets**: Default `IN / MID / OUT` filmstrip tiles (`--contact-mode filmstrip`) with automatic 16:9 / 9:16 orientation layout and HDR-to-Rec.709 color correction.
- **Beat-Synced Editing (`--detect-beats` & `beat_anchor`)**: Audio onset envelope beat detection and automatic `bgm_start` calculation to lock key cuts onto musical downbeats.
- **Fast 720p Preview (`--preview`) & Tight Bounding-Box Overlays**: Auto-crops RGBA text PNGs to minimal even bounding boxes and adds a grain-free 720p 30fps preview mode.
- **Auto-Contrast Intro/Outro Protection**: Samples opening/closing frame luma to automatically strengthen intro dimming or advance outro fade-out on bright backgrounds.
- **Per-Clip ASMR Audio & Auto BGM Ducking**: Added `ambient`, `mute`, and `duck_bgm` per-clip controls without invalidating video caches.
- **Continuous Framing (`pan_x` / `pan_y`) & YouTube Chapter Auto-Sync (`--sync-doc`)**: Fine-grained crop offsets and automatic `docs/themes/<theme_id>_timeline.md` chapter generation.
- **GPX Animated Map Outro (`gpx_map_outro.py`)**: Generates animated GPS route outro videos for running/hiking themes.

---

## [1.0.0] - 2026-11-22

### Added
- Initial release of **ReelCraft** for macOS Apple Silicon:
  - Two-phase highlight selection (`auto_highlight_edit.py`) with VideoToolbox 480p hardware acceleration, optical-flow stability + visual scoring, UTC `creation_time` alignment, and `--multi-pool` long-clip extraction.
  - Decoupled 4K 60fps 16:9 cinematic & 9:16 Reels rendering engine (`cinematic_render_engine.py`) with iPhone HLG-to-Rec.709 conversion, Pillow 4K title/caption/outro overlays, hard-cut lossless block concatenation, clip caching, and YouTube 1920×1080 thumbnail generation.
