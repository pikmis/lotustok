import tempfile
import unittest
from pathlib import Path

from margyt import dexpatch as patch


class MaterialPortTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def fixture(self, owner, body):
        path = Path(self.root, owner[1:-1] + ".smali")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f".class public {owner}\n.super Ljava/lang/Object;\n{body}", encoding="utf8")
        return path

    def test_analytics_guard_keeps_original_path_and_skips_other_classes(self):
        method = """.method public static onEventV3(Ljava/lang/String;)V
    .registers 1
    invoke-static {p0}, LExample;->record(Ljava/lang/String;)V
    return-void
.end method
"""
        log = self.fixture(patch.APPLOG_UTILS_CLASS, method)
        other = self.fixture("LExample;", method)
        for _ in range(2):
            patch.rewrite_anchored(self.root)
        text = log.read_text()
        self.assertEqual(text.count("Telemetry;->block()Z"), 1)
        self.assertIn(".registers 2", text)
        self.assertIn("if-eqz v0, :margyt_tele_pass", text)
        self.assertLess(text.index("    :margyt_tele_pass"), text.index("->record"))
        self.assertNotIn("Telemetry;", other.read_text())

    def test_bubble_hook_runs_after_background(self):
        path = self.fixture(patch.IM_BUBBLE_UTILS_CLASS,
            "    invoke-virtual {v3, v4}, Landroid/view/View;->setBackground(Landroid/graphics/drawable/Drawable;)V\n")
        for _ in range(2):
            patch.rewrite_anchored(self.root)
        text = path.read_text()
        self.assertEqual(text.count("ChatM3;->onBubbleView"), 1)
        self.assertLess(text.index("setBackground"), text.index("{v3 .. v3}"))

    def test_compose_corners_on_47_2_41(self):
        path = self.fixture(patch.SETTINGS_CELL_BODY,
            "    invoke-static {v8, v8, v7, v7, v0}, LX/0LT6;->LIZIZ(FFFFLX/0Lx7;)LX/0LWG;\n")
        for _ in range(2):
            patch.rewrite_compose_settings_m3(self.root)
        text = path.read_text()
        self.assertEqual(text.count("TikTokSettingsM3;->composeCornerDp(F)F"), 2)
        self.assertIn("move-result v8", text)
        self.assertIn("move-result v7", text)
