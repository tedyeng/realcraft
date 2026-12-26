# Changelog

All notable changes to **ReelCraft** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/).

---

## [Unreleased]

### Added
- **YouTube Data API v3 Publishing Pipeline (`reelcraft/youtube/`, `reelcraft publish`, Phases 1–3)**:
  - **Phase 1 — MVP**:
    - Added `YouTubePublishSpec`, `EditionSpec.youtube`, and `ThumbnailSpec.edition` in `reelcraft/models.py`, plus `extract_chapters_from_description()` and `validate_youtube_chapters()` in `reelcraft/timeline.py` (all optional and 100% backwards-compatible with existing `projects/*.py`).
    - Added pure-stdlib OAuth 2.0 RFC 8252 PKCE (`S256`) + `state` loopback flow (`127.0.0.1:0`, ignores `/favicon.ico`, checks `"installed"` key, `access_type=offline&prompt=consent`, `0700`/`0600` atomic writes, `invalid_grant` 7-day Testing hint, channel verification) in `reelcraft/youtube/auth.py`.
    - Added rotation-aware `ffprobe` inspection, quote/comma-aware tag length check, RFC 3339 future schedule validation, preview/720p guard, Shorts detection/warnings, and layered metadata merging in `reelcraft/youtube/metadata.py`.
    - Added 16 MiB streaming resumable upload (`NoRedirectHandler`, `308 Resume Incomplete` offset recovery, `5xx` query-and-retry, single `401` refresh cap per chunk, `404`/`410` session rebuild, `403 quotaExceeded` fail-fast, `~/.cache/reelcraft/youtube/sessions/` checkpointing with `metadata_hash` invalidation), Shorts `processingDetails` polling before `thumbnails.set`, `status`, and Read-Modify-Write whitelist `update` (strips read-only fields & stale `publishAt`, thumbnail-only skips `videos.list`/`videos.update`) in `reelcraft/youtube/uploader.py`.
    - Added `reelcraft publish {auth,upload,status,update}` CLI (with immediate `video_id`/URL output, standalone `--video`, `--dry-run`, and `--yes`), `.gitignore`/`.env.example` rules, and `docs/07-youtube-api-setup.md`.
  - **Phase 2 — Draft Parsing, AI Copy, Playlists & Publish History**:
    - Added `reelcraft/youtube/draft.py` supporting `docs/themes/<id>.md` parsing (Patterns A, B, and C), edition-scoped `_timeline.md` chapter isolation, optional Gemini `--ai` copy generation (`reelcraft publish draft [--ai]`), and wired Layer 4 doc resolution into `resolve_upload_metadata()`.
    - Added `reelcraft/youtube/history.py` with paginated playlist matching/creation/insertion (`--playlist`, `--create-playlist`), fast first/last 1 MiB file fingerprinting (`publish_history.json` atomic updates), immediate `video_id` persistence for partial-success recovery, and duplicate-upload guard (override with `--force`).
  - **Phase 3 — Render Workflow Integration & Multi-Edition Batch Scheduling**:
    - Integrated opt-in `--publish` (plus `--dry-run`, `--privacy`, `--publish-at`, `--schedule-interval`, `--playlist`, `--cross-link`, `--allow-preview`, `--yes`) into `run_theme_cli` (`reelcraft/cli.py`), blocking `--preview --publish` unless `--allow-preview`, failing fast on invalid `--schedule-interval`, running `--thumbnails` before publishing, and passing the 4K master `_4K.mp4` path instead of `_720p.mp4`/`_1080p.mp4` share files.
    - Added multi-edition batch support (`--edition short,A` or `all`) and `publish_rendered_editions()` in `reelcraft/youtube/cli.py` with upfront preflight & duplicate checks, `compute_staggered_publish_times()`, and idempotent Read-Modify-Write sibling cross-linking (`append_cross_links_to_description()`).
    - Added comprehensive offline unit tests in `tests/test_youtube_publish.py`.
  - **Live Verification & Setup Docs Update (2026-12-25)**:
    - Verified end-to-end YouTube publishing on macOS Apple Silicon (`publish auth` PKCE loopback → 16 MiB chunked resumable upload of a 273.2 MB 4K60 9:16 Short → `processingDetails` polling → automatic custom thumbnail upload).
    - Updated `docs/07-youtube-api-setup.md` for the new Google Auth Platform UI (`測試使用者` / `403: access_denied` troubleshooting, `品牌` page requirements for `In production`, Desktop App checkbox note, and YouTube ≥ 10s chapter check).
- **Clip Speed Control & High-Contrast Caption Pill (`reelcraft/models.py`, `reelcraft/cache.py`, `reelcraft/overlays.py`, `reelcraft/renderer.py`)**:
  - Added optional `speed: float = 1.0` to `clip(...)` with cache key (`spd`), `setpts`, and `atempo` support.
  - Added optional `caption_bg_alpha: int = 178` to `ThemeProject` and `create_lower_left_caption_png(..., bg_alpha=...)` with soft outer pill drop shadow and strengthened text shadow when `bg_alpha >= 200` for backlit legibility.
- **2024 Tokyo Ginkgo Reels (`projects/*_2024_reel.py`)**:
  - Added 4 native 9:16 4K60 HDR Reels (`jingu_gaien_2024_reel.py`, `teamlab_planets_2024_reel.py`, `mt_takao_2024_reel.py`, `imperial_inui_2024_reel.py`) with synced timeline docs under `docs/themes/` and updated `projects/README.md` (35 completed themes total).

### Fixed
- **`tests/test_youtube_publish.py`**: Joined the loopback helper thread before asserting OAuth callback status codes in `test_auth_dir_permissions_https_uris_and_loopback_rejects_bad_state_without_aborting`, eliminating a race condition.

---

## [2.6.0] - 2026-12-24

### Added
- **Cross-Platform Linux / CI Encoding & Font Fallback (`reelcraft/models.py`, `reelcraft/overlays.py`)**:
  - Added `use_software_encode()`, `_double_bitrate()`, and `video_encoder_args()` so non-macOS hosts or `REELCRAFT_SOFTWARE_ENCODE=1` automatically fall back from VideoToolbox (`hevc_videotoolbox` / `h264_videotoolbox`) to `libx264` with 2× VBV `-bufsize`.
  - Added `load_truetype_font()` with macOS (Hiragino / Songti TC) → Linux (Noto CJK / DejaVu) → Pillow default fallback, routed across `overlays.py`, `thumbnails.py`, and `gpx.py`.
- **GitHub Actions CI & Ruff Linting (`.github/workflows/ci.yml`, `pyproject.toml`)**:
  - Added `[project.optional-dependencies] dev = ["ruff>=0.6.0"]` and `[tool.ruff]` configuration, plus Ubuntu GitHub Actions CI running `ruff check .`, `node --check`, and the full `unittest` suite under `REELCRAFT_SOFTWARE_ENCODE=1`.
- **Unified Package Modules & Shared Media Utilities (`reelcraft/media.py`, `reelcraft/{scanner,curator,music,critic,gpx}.py`)**:
  - Consolidated the 5 standalone root scripts into the `reelcraft` package (`reelcraft.scanner`, `reelcraft.curator`, `reelcraft.music`, `reelcraft.critic`, `reelcraft.gpx`) with a shared `reelcraft/media.py` (`IMAGE_SUFFIXES`, `AUDIO_EXTENSIONS`, `top_quartile_sharpness`, `sample_gray_frame`).
  - Converted root `auto_highlight_edit.py`, `theme_slot_curator.py`, `music_catalog.py`, `video_critic.py`, and `gpx_map_outro.py` into thin `sys.modules` compatibility shims preserving 100% backwards compatibility for CLI invocations, imports, and mocks.
- **Parallax CLI `--mode green` (`reelcraft/parallax.py`)**:
  - Exposed `--mode green` in `reelcraft parallax key` CLI alongside `magenta` and `sky`.
- **Expanded Test Suite (89 Total Tests)**:
  - Added 22 regression tests across `tests/test_render_engine.py`, `tests/test_music_and_critic.py`, `tests/test_theme_slot_curator.py`, `tests/test_gpx_map_outro.py`, `tests/test_parallax.py`, and `tests/test_recall_scoring.py`, including validation of all 32 `projects/*.py` files.

### Changed
- **Lossless Intermediate Audio Passes (`reelcraft/renderer.py`)**:
  - Switched intermediate render passes (prior to custom intro/outro `xfade` or BGM `amix`) to `.mov` + uncompressed `pcm_s16le` so audio is AAC-encoded only once at final output.
- **Performance Optimizations (`reelcraft/cache.py`, `reelcraft/thumbnails.py`, `reelcraft/parallax_assets.py`, `reelcraft/gpx.py`, `reelcraft/scanner.py`, `reelcraft/music.py`)**:
  - Single-pass `cv2.warpAffine` + `memoryview` piping for static still clips; resolution-scaled cache bitrate (`8M` / `20M` / `65M`).
  - Vectorized 1D thumbnail gradient + `np.multiply` (~7× speedup at 1080p); 1D vignette broadcasting and `cv2.convertScaleAbs` fade-out in GPX outro.
  - Replaced three `O(K·W·H)` connected-component speck-removal loops in `parallax_assets.py` with `O(W·H)` NumPy LUT `_filter_connected_specks`.
  - Decoded scanner contact sheet frames in memory via `image2pipe` PNG (eliminating temp `.jpg` disk churn) and parallelized `preflight_check_edition` clip probing via `ThreadPoolExecutor`.
- **Updated `projects/theme_template.py` & Internal Imports**:
  - Updated all internal `reelcraft/` modules (`cli.py`, `audio.py`, `parallax.py`, `scanner.py`) and `projects/theme_template.py` to import directly from `reelcraft.*`.

### Fixed
- **Renderer Hardening (`reelcraft/renderer.py`)**:
  - Unified custom intro/outro joining via `_xfade_join_videos` (handles silent custom outro with `anullsrc`, clamps `xf_dur`, applies scale/crop in both 4K & preview).
  - Added fail-fast validation for missing configured `bgm_tracks` (with explicit notice when `music_dir=None` for `--no-music`), fixed empty-title `has_intro_dim` regression, shifted `beat_anchor` offset after `custom_intro_video`, and escaped FFmpeg concat paths.
- **Concurrent Cache Safety (`reelcraft/cache.py`)**:
  - Added reference-counted per-key `_CacheKeyLockEntry` locks (`_acquire_cache_key_lock`), atomic temp-file + `os.replace`, corrupted cache auto-recovery with `stderr` warning, fail-fast missing source check, and `TemporaryFile` stderr capture (preventing FFmpeg pipe deadlocks).
- **Audio, GPX, Curator, Critic, Scanner & Parallax Recorder Fixes**:
  - Fixed `two_chapter` fade-out curve, non-negative `p1_dur` guard, 4+ track chaining, and `detect_bgm_beats` empty-lag guard in `reelcraft/audio.py`.
  - Fixed GPX 1.0/1.1/no-namespace XML parsing, all-zero cadence fallback, `MAX_MAP_TILES=256` guard, `fetch_tile` 3× retry + atomic write, and `finally` exception preservation in `reelcraft/gpx.py`.
  - Updated `FALLBACK_VLM_MODELS`, enforced dict JSON validation in `call_gemini_json`, and anchored default draft output to `REPO_ROOT / "projects"` in `reelcraft/curator.py`; added `stderr` warning on `delete_gemini_file` failure and `bar_h=0` verification in `reelcraft/critic.py`; fixed `trans_dur=0.0` falsy handling in `reelcraft/music.py`; added per-video error resilience and `stderr=DEVNULL` in `reelcraft/scanner.py`.
  - Synced `reelcraft/parallax_template/app.js` across showcases and hardened `tools/record_parallax.mjs` (`decodeURIComponent`, bounded stderr, stdin drain/exit race, and independent `try/catch` cleanup for `ffmpegProc`, `browser`, and `server`).

---

## [2.5.0] - 2026-12-24

### Added
- **Clean-UI Cinema Recording Mode (`--clean-ui` / `?cinema=1`)**:
  - Added `?cinema=1` support in `reelcraft/parallax_template/app.js` and `styles.css` (`body.is-cinema`) plus `--clean-ui` CLI flags on `tools/record_parallax.mjs` and `reelcraft/parallax.py` (`record_parallax_video(clean_ui=True)`) to hide corner navigation, right-edge chapter dots, and finale action buttons when recording parallax intros for films.
- **Hakuba Happo-ike 4K 2.5D Parallax Showcase (`showcase/hakuba-happo-parallax/`)**:
  - Added `projects/hakuba_happo_parallax.json` (5 alpine elevation scenes from 2026-10-29 Sony A7C II photos `A7C02268`–`A7C02458` with 3-plane RGBA layers and 4 physical wipes), built `showcase/hakuba-happo-parallax/`, whitelisted its 4K WebP layers in `.gitignore`, added its exhibition card to `showcase/index.html`, and added automated hygiene verification in `tests/test_parallax.py`.
- **Sub-Pixel Still Ken Burns & 2-Pass Optical-Flow Stabilization (`reelcraft/cache.py`, `reelcraft/models.py`)**:
  - Added OpenCV `_render_still_image_clip()` (`2.5×` `INTER_AREA` pre-downscale + `INTER_CUBIC` `cv2.warpAffine`, cache key `"still_mode": "subpixel_v2"`) to eliminate FFmpeg `zoompan` pixel-step jitter on still photos.
  - Added `stabilize: bool = False` on `clip()` and 2-pass OpenCV optical-flow stabilizer `_stabilize_video_clip()` (`goodFeaturesToTrack` + `calcOpticalFlowPyrLK` + `estimateAffinePartial2D` + Gaussian trajectory smoothing + `1.07×` zero-border crop, cache key `"stab": True`).
- **Automated Anti-Jump-Cut Preflight Gates (`music_catalog.py`)**:
  - Added `compute_frame_similarity()`, `_inspect_clip_edges()`, `same_file_jump_cut` (same-source jumps with `gap >= 0.25s`), and `similar_framing_jump_cut` (cross-file hard cuts with SSIM `>= 0.72`, suppressed on `fadeblack`).
- **Green-Screen Keying, Chrome Fallback, Image Thumbnails & Overlay Controls**:
  - Added `chroma_key_green_to_rgba` (`mode="green"`) in `reelcraft/parallax_assets.py`, macOS system Chrome fallback in `tools/record_parallax.mjs`, and direct image thumbnail input with EXIF transpose in `reelcraft/thumbnails.py`.
  - Added `title_y_ratio`, `title_scrim_alpha`, and `outro_font_scale` controls, Songti TC font fallback in `reelcraft/overlays.py`, and higher-contrast pure-white chapter captions.
- **2024 Tohoku & Kanto Sakura 4K60 Project & 2.5D Parallax Showcase**:
  - Added `projects/tohoku_tokyo_sakura_2024.py` (`short` & `C` Slow TV editions), `docs/themes/tohoku_tokyo_sakura_2024.md`, and `docs/themes/tohoku_tokyo_sakura_2024_timeline.md`.
  - Added `projects/tohoku_tokyo_sakura_parallax.json`, built `showcase/tohoku-tokyo-sakura-parallax/` (5 scenes with soft crossfades and dark gradient scrims), whitelisted its 4K WebP layers in `.gitignore`, and added its exhibition card to `showcase/index.html`.
- **New Taipei Outdoor & Culinary Projects**:
  - Added `qixingshan_snow_2024.py` (+ GPX), `neihu_three_peaks_2025.py` (+ GPX), `gouyinqin_pingjing_sakura_2025_reel.py`, `matcha_mochi_taro_basque_2026_reel.py`, and their `docs/themes/*_timeline.md` files.
- **Expanded Test Suite (67 Total Tests)**:
  - Expanded `tests/test_render_engine.py`, `tests/test_music_and_critic.py`, and `tests/test_parallax.py` covering still-image Ken Burns, 2-pass video stabilization, jump-cut preflight rules, and green chroma-keying.

### Changed
- **Default Parallax Recording Output to `~/Movies` (`reelcraft parallax record`)**:
  - Made `--out` optional in `reelcraft parallax record` (`resolve_default_parallax_output()`), defaulting output to `~/Movies/<project_id>_<res>.mp4` (or `_PREVIEW.mp4` with `--preview`, respecting `VIDEO_OUTPUT_DIR` and `--output-dir`).
- **Integrated 2.5D Parallax Intros into `projects/hakuba_happo_2026.py`**:
  - Updated `DEFAULT_SSD` to `/Volumes/Super SSD/Video/2026/長野白馬村賞楓/10-29/八白馬方池影片素材` and pointed `PARALLAX_INTRO_15S` / `PARALLAX_INTRO_29S` to `DEFAULT_OUTPUT_DIR` (`~/Movies` / `VIDEO_OUTPUT_DIR`).
  - Prepended `--clean-ui --bgm none` 4K60 parallax intros via `custom_intro_video` (`15s` intro on `short`; `29s` intro on `A`, `B`, `C`) with `fadeblack` `0.60s` transitions and `custom_intro_skip_title=True`, and extended `A`'s `bgm_tracks` with `THE_FOLK` to cover the ~3m38s runtime.

### Fixed
- **Unified Letterbox Bars & Outro Hold Timing (`reelcraft/renderer.py`)**:
  - Applied matching `bar_h` top/bottom `drawbox` letterbox bars to `custom_intro_video` for seamless aspect ratio from `00:00`.
  - Fixed `use_black_outro_hold` + `has_custom_intro` `total_dur` overwrite bug and guarded `auto_contrast` against overriding `fade_out_sec` when `outro_black_hold_sec > 0`.
- **Resource & FFmpeg 8/9 Compatibility Fixes**:
  - Explicitly closed `proc.stderr` in `_render_still_image_clip()` (`reelcraft/cache.py`) and replaced deprecated `-vsync 0` with `-fps_mode passthrough` in `tests/test_render_engine.py`.

---

## [2.4.0] - 2026-12-12

### Added
- **4K 2.5D Parallax Microsite & Video Pipeline (`reelcraft parallax`)**:
  - Added `reelcraft/parallax.py`, `reelcraft/parallax_assets.py`, `reelcraft/parallax_template/` (`index.html.tmpl`, `styles.css`, `app.js`), `projects/hakuba_sanzan_parallax.json`, and `tools/record_parallax.mjs` for data-driven 2.5D scroll-parallax sites and native `720p`/`1080p`/`4K60` Playwright + FFmpeg VideoToolbox recording synced with `music_catalog.py` (`--bgm auto` and `natural_end_sec` duration alignment).
  - Registered unified CLI subcommands `reelcraft parallax {build,record,key,contrast}` supporting RAW `.ARW`/`.DNG` plate development, `#FF00FF` magenta & blue-sky chroma-keying with despill cleanup, seamless horizontal wipe synthesis, and local contrast verification.
- **WCAG 2.1 Pixel Contrast Auditor (`reelcraft/contrast.py`)**:
  - Added pure-NumPy `srgb_to_linear()`, `relative_luminance()`, `contrast_ratio()`, `audit_region_contrast()` (`median`, `p15`, 3×2 `cell_min`, `last_line`, and `bg_std`), and `audit_image_boxes()`.
  - Hooked non-blocking contrast preflight checks (`[對比預檢] PASS / WARN`) into `reelcraft/thumbnails.py` for landscape YouTube thumbnails and vertical Reels covers.
- **Custom Intro Video Prepending (`EditionSpec.custom_intro_video`)**:
  - Added `custom_intro_video`, `custom_intro_trans`, `custom_intro_trans_dur`, and `custom_intro_skip_title` on `EditionSpec` in `reelcraft/models.py` and `reelcraft/renderer.py`, with automatic aspect-fill scaling/cropping, silent `anullsrc` synthesis for video-only intros, and timeline offset shifting (`clip_timeline_events`, `caption_events`, `chapter2_start`) for accurate audio ducking and YouTube Chapters.
- **Interactive Showcase & GitHub Pages Deployment (`showcase/` & `.github/workflows/pages.yml`)**:
  - Added responsive gallery index `showcase/index.html` and the 5-scene Hakuba Sanzan 4K 2.5D showcase (`showcase/hakuba-sanzan-parallax/` + whitelisted 4K WebP layers in `.gitignore`), alongside an automated GitHub Actions Pages workflow (`.github/workflows/pages.yml`).
- **Ramped Audio Ducking, Dialogue Subtitles & GPX Walk Mode**:
  - Added `audio_ramp_sec`, per-clip float `duck_bgm`, and `EditionSpec.subtitles` dialogue overlays in `reelcraft/audio.py` / `renderer.py` (`create_dialogue_subtitle_png`), GPX `walk` mode with finish markers and Traditional Chinese glyph fallback in `gpx_map_outro.py`, plus new outdoor projects (`qilian_wujian_hike_2025.py`, `shuangxi_walk_2026.py`, and their paired `*_gpx.json` configs).
- **Expanded Test Suite (60 Total Tests)**:
  - Added `tests/test_contrast.py` and `tests/test_parallax.py` covering luminance math, region contrast thresholds, magenta/blue-sky keying, seamless wipe generation, static site build hygiene, CLI dispatch, and end-to-end FFmpeg `custom_intro_video` rendering (up from 47 tests in `v2.3.0`).

---

## [2.3.0] - 2026-12-05

### Added
- **Modular `reelcraft/` Package & Packaging (`pyproject.toml`)**:
  - Split the monolithic 1,621-line `cinematic_render_engine.py` into clean single-responsibility submodules under `reelcraft/` (`models.py`, `overlays.py`, `audio.py`, `cache.py`, `timeline.py`, `thumbnails.py`, `renderer.py`, `cli.py`, `__main__.py`), while keeping `cinematic_render_engine.py` as a 100% backwards-compatible re-export facade for all 24 `projects/*.py` files.
  - Added `pyproject.toml` (`requires-python >= 3.11`, `numpy`, `opencv-python-headless`, `pillow`), `reelcraft.__version__ = "2.3.0"`, and the unified `reelcraft` CLI entrypoint (`scan`, `music`, `preflight`, `render`, `review`, `gpx`).
- **5 Title Overlay Templates (`title_style`)**:
  - Added `title_style` presets (`classic_center`, `outdoor_hud`, `kinetic_watermark`, `magazine_editorial`, `vertical_stamp`) along with `title_badge`, `title_stats`, `title_watermark`, `title_seal`, and `title_accent_rgba` on `ThemeProject`.
- **Pure Timeline Planner & Cache Schema Versioning**:
  - Extracted FFmpeg-independent `compute_timeline_plan()` for deterministic block grouping, transition offset deduction, `beat_anchor` alignment, and chapter timing calculation.
  - Added `CACHE_SCHEMA_VERSION = 1` to `get_cached_clip()` MD5 cache keys to prevent stale `.clip_cache/` hits after future filter updates.
- **`.cube` LUT (`lut3d`) Support for Dual-Camera Color Grading**:
  - Added optional `lut: Optional[str] = None` to `clip()` and `ThemeProject` (resolving absolute paths or relative `luts/` files, with per-clip `lut=""` override), fail-fast path validation, cache-key isolation, and `lut3d=file='...'` filter insertion before `format=yuv420p` to preserve 10-bit Log depth.
- **Data-Driven `GpxOutroConfig` (`gpx_map_outro.py`)**:
  - Added `GpxLandmark` and `GpxOutroConfig` (with `BUILTIN_PRESETS` for `imperial_palace` and `neihu_heart`, plus `--config <route.json>` support) and configurable `tz_offset_hours`.
- **Expanded Offline Test Suite**:
  - Added `tests/test_render_engine.py` and `tests/test_gpx_map_outro.py` (47 total tests).

### Changed
- **Unified Default VLM Model (`auto_highlight_edit.py` & `theme_slot_curator.py`)**:
  - Changed `--vlm-model` default in `auto_highlight_edit.py` from hardcoded `"gemini-2.5-flash"` to `None`, delegating dynamically to `theme_slot_curator.DEFAULT_VLM_MODEL` (`"gemini-flash-latest"`) so `FALLBACK_VLM_MODELS` activates consistently across all entrypoints.
- **Vectorized Thumbnail Gradient Overlay**:
  - Replaced pure-Python per-pixel nested loops in `render_thumbnails()` with NumPy-vectorized `build_thumbnail_gradient_overlay()` (pixel delta `<= 1`, sub-50ms for `1920x1080`).
- **Consolidated `auto_highlight_edit.py --phase 2`**:
  - Removed duplicate `create_cinematic_title_png()` and hand-written FFmpeg filter assembly; `run_phase2()` now delegates to `reelcraft.renderer.render_edition()` with a deprecation notice.
- **Removed Hardcoded Personal Path in `gpx_map_outro.py`**:
  - Removed `DEFAULT_GPX = Path("/Users/tedyeng/...")`; `--gpx` is now a required CLI argument.

### Fixed
- **10-bit Log LUT Filter Order (`reelcraft/cache.py`)**: Applied `lut3d` prior to `format=yuv420p` in `build_clip_vf()` to avoid 8-bit truncation banding on non-HDR Log clips (e.g., Sony S-Log3).
- **Unified CLI Help Forwarding (`reelcraft/cli.py`)**: Set `add_help=False` on `render` and `preflight` subparsers so `reelcraft render <theme_id> --help` forwards full edition/render flags and `reelcraft render --help` prints subcommand usage cleanly.
- **Empty Intro/Outro Overlay Guard (`reelcraft/renderer.py`)**: Skipped generating blank title/outro PNGs and attaching redundant 4K RGBA `overlay` filters when `title_main`/`title_sub`/`outro_text` are empty or `intro_dim_alpha <= 0`.
- **GPX Right-Aligned Start Leader & Empty ROI Guard (`gpx_map_outro.py`)**: Replaced hardcoded gold leader color with `config.accent_soft_rgb` for `start_align="right"` and guarded empty `stats_rgba` / `outro_rgba` ROIs against `ValueError`.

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
