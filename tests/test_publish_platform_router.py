"""Offline tests for unified `reelcraft publish --platform {yt,ig,all}` router."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from reelcraft.cli import run_theme_cli
from reelcraft.models import EditionSpec, ThemeProject
from reelcraft.youtube.cli import main as publish_main, publish_rendered_editions


def _make_mixed_project(root: Path) -> ThemeProject:
    return ThemeProject(
        theme_id="mixed_demo",
        source_dir=root,
        title_main="Mixed Demo",
        title_sub="DEMO",
        outro_text="FIN",
        output_dir=root,
        music_dir=None,
        format_mode="landscape",
        editions={
            "short": EditionSpec(name="直式版", output_stem="mixed_short", clips=[]),
            "A": EditionSpec(name="橫式版", output_stem="mixed_a", clips=[]),
        },
    )


class TestPublishPlatformRouter(unittest.TestCase):
    def test_non_upload_subcommands_reject_all_and_update_rejects_ig(self):
        for args in (
            ["auth", "--platform", "all"],
            ["draft", "demo", "--platform", "all"],
            ["status", "ID123", "--platform", "all"],
            ["update", "ID123", "--platform", "ig"],
            ["update", "ID123", "--platform", "all"],
        ):
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                publish_main(args)
            self.assertEqual(ctx.exception.code, 1)
            self.assertIn("錯誤", err.getvalue())

    def test_draft_status_auth_route_to_ig(self):
        with patch("reelcraft.instagram.cli.cmd_ig_auth") as mock_auth, \
             patch("reelcraft.instagram.cli.cmd_ig_draft") as mock_draft, \
             patch("reelcraft.instagram.cli.cmd_ig_status") as mock_status:
            publish_main(["auth", "--platform", "ig", "--verify-only"])
            publish_main(["draft", "jindaiji_2026_reel", "--platform", "ig"])
            publish_main(["status", "12345", "--platform", "ig"])
        mock_auth.assert_called_once()
        mock_draft.assert_called_once()
        mock_status.assert_called_once()

    def test_upload_all_rejects_single_file_overrides(self):
        for flag in ("--draft", "--token-path", "--history-path"):
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                publish_main(["upload", "--platform", "all", "--video", "/tmp/a.mp4", flag, "/tmp/x"])
            self.assertEqual(ctx.exception.code, 1)
            self.assertIn(flag, err.getvalue())

    def test_upload_all_filters_9x16_for_ig_and_landscape_only_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_mixed_project(root)
            short_1080 = root / "mixed_short_1080p.mp4"
            short_4k = root / "mixed_short_4K.mp4"
            land_4k = root / "mixed_a_4K.mp4"
            for p in (short_1080, short_4k, land_4k):
                p.write_bytes(b"mp4")

            def fake_probe(path):
                if "mixed_short" in Path(path).name:
                    return {"width": 1080, "height": 1920, "duration": 25.0, "has_audio": True}
                return {"width": 3840, "height": 2160, "duration": 60.0, "has_audio": True}

            yt_seen = []
            ig_seen = []

            def fake_yt(project, targets, **kwargs):
                yt_seen.extend(targets)
                return [{"id": "YT1"}]

            def fake_ig(project, targets, **kwargs):
                ig_seen.extend(targets)
                return [{"media_id": "IG1"}]

            out = io.StringIO()
            with patch("reelcraft.publish_common.probe_video_details", side_effect=fake_probe), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", wraps=publish_rendered_editions) as spy_yt, \
                 patch("reelcraft.instagram.cli.publish_rendered_editions_ig", side_effect=fake_ig), \
                 redirect_stdout(out):
                # Patch only inner YT branch by spying recursively via conditional side effect
                def route_yt(p, targets, **kwargs):
                    if kwargs.get("platform") == "yt":
                        return fake_yt(p, targets, **kwargs)
                    return publish_rendered_editions(p, targets, **kwargs)

                spy_yt.side_effect = route_yt
                res = publish_rendered_editions(
                    proj,
                    [("short", short_4k), ("A", land_4k)],
                    platform="all",
                    dry_run=True,
                )

            self.assertEqual(len(yt_seen), 2)
            self.assertEqual(ig_seen, [("short", short_1080)])
            self.assertEqual(len(res), 2)
            self.assertIn("自動略過 Instagram", out.getvalue())

            # Pure landscape -> IG is clean no-op, exits cleanly
            ig_seen.clear()
            with patch("reelcraft.publish_common.probe_video_details", side_effect=fake_probe), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=lambda p, t, **kw: (
                     [{"id": "YT_LAND"}] if kw.get("platform") == "yt" else publish_rendered_editions(p, t, **kw)
                 )), \
                 patch("reelcraft.instagram.cli.publish_rendered_editions_ig", side_effect=fake_ig), \
                 redirect_stdout(io.StringIO()):
                res_land = publish_rendered_editions(proj, [("A", land_4k)], platform="all", dry_run=True)
            self.assertEqual(ig_seen, [])
            self.assertEqual(res_land, [{"id": "YT_LAND"}])

    def test_upload_all_partial_failure_isolation_and_retry_cmd(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_mixed_project(root)
            short_1080 = root / "mixed_short_1080p.mp4"
            short_4k = root / "mixed_short_4K.mp4"
            short_1080.write_bytes(b"mp4")
            short_4k.write_bytes(b"mp4")

            probe_vert = {"width": 1080, "height": 1920, "duration": 25.0, "has_audio": True}
            saved = []

            # Case 1: YT succeeds, IG fails
            def yt_ok(p, t, **kw):
                if kw.get("platform") == "yt":
                    saved.append("yt_done")
                    return [{"id": "YT1"}]
                return publish_rendered_editions(p, t, **kw)

            err = io.StringIO()
            with patch("reelcraft.publish_common.probe_video_details", return_value=probe_vert), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=yt_ok), \
                 patch("reelcraft.instagram.cli.publish_rendered_editions_ig", side_effect=RuntimeError("IG boom")), \
                 redirect_stderr(err), \
                 self.assertRaises(SystemExit) as ctx:
                publish_rendered_editions(proj, [("short", short_4k)], platform="all", dry_run=False)

            self.assertEqual(ctx.exception.code, 1)
            self.assertEqual(saved, ["yt_done"])
            self.assertIn("reelcraft publish upload mixed_demo --platform ig --edition short", err.getvalue())

            # Case 2: YT fails, IG succeeds
            saved.clear()
            err2 = io.StringIO()

            def yt_fail(p, t, **kw):
                if kw.get("platform") == "yt":
                    raise RuntimeError("YT boom")
                return publish_rendered_editions(p, t, **kw)

            def ig_ok(p, t, **kw):
                saved.append("ig_done")
                return [{"media_id": "IG1"}]

            with patch("reelcraft.publish_common.probe_video_details", return_value=probe_vert), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=yt_fail), \
                 patch("reelcraft.instagram.cli.publish_rendered_editions_ig", side_effect=ig_ok), \
                 redirect_stderr(err2), \
                 self.assertRaises(SystemExit) as ctx2:
                publish_rendered_editions(proj, [("short", short_4k)], platform="all", dry_run=False)

            self.assertEqual(ctx2.exception.code, 1)
            self.assertEqual(saved, ["ig_done"])
            self.assertIn("reelcraft publish upload mixed_demo --platform yt --edition short", err2.getvalue())

    def test_upload_all_warns_when_privacy_or_publish_at_given(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_mixed_project(root)
            v = root / "mixed_a_4K.mp4"
            v.write_bytes(b"mp4")
            err = io.StringIO()
            with patch("reelcraft.publish_common.probe_video_details", return_value={"width": 3840, "height": 2160, "duration": 30.0, "has_audio": True}), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=lambda p, t, **kw: (
                     [{"id": "YT1"}] if kw.get("platform") == "yt" else publish_rendered_editions(p, t, **kw)
                 )), \
                 redirect_stderr(err), \
                 redirect_stdout(io.StringIO()):
                publish_rendered_editions(proj, [("A", v)], platform="all", privacy_status="private", dry_run=True)
            self.assertIn("僅套用至 YouTube", err.getvalue())

    def test_poll_interval_platform_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_mixed_project(root)
            v = root / "mixed_short_1080p.mp4"
            v.write_bytes(b"mp4")
            seen_polls = {}

            with patch("reelcraft.cli._load_theme_project", return_value=proj), \
                 patch("reelcraft.instagram.cli.publish_rendered_editions_ig", side_effect=lambda p, t, **kw: seen_polls.setdefault("ig", kw["poll_interval"])), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=lambda p, t, **kw: seen_polls.setdefault("yt", kw["poll_interval"])), \
                 patch("reelcraft.youtube.cli._upload_single_prepared"):
                publish_main(["upload", "mixed_demo", "--platform", "ig", "--edition", "short", "--dry-run"])
            self.assertEqual(seen_polls["ig"], 5.0)

    def test_render_publish_forwards_platform_and_ig_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj = _make_mixed_project(root)
            captured = {}

            def fake_render(project, ed_key, **kwargs):
                return root / f"{project.editions[ed_key].output_stem}_4K.mp4"

            def fake_pub(project, targets, **kwargs):
                captured.update(kwargs)
                return []

            with patch("reelcraft.cli.render_edition", side_effect=fake_render), \
                 patch("reelcraft.youtube.cli.publish_rendered_editions", side_effect=fake_pub):
                run_theme_cli(
                    proj,
                    ["--edition", "short", "--publish", "--platform", "all", "--thumb-offset", "4.5s", "--no-preview-thumbs", "--dry-run"],
                )
            self.assertEqual(captured["platform"], "all")
            self.assertEqual(captured["thumb_offset"], "4.5s")
            self.assertTrue(captured["no_preview_thumbs"])


if __name__ == "__main__":
    unittest.main()
