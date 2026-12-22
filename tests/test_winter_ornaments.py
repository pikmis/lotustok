"""Check slot stability and spacing using the same Java layout as the Android view."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "inject/java/cat/narezany/margyt/WinterOrnaments.java"
CHECK = """
package cat.narezany.margyt;

class CheckWinter {
    public static void main(String[] args) {
        WinterOrnaments previous = new WinterOrnaments(0);
        for (int count : new int[] {1, 100, 500, 902, 1000, 2000, 5000}) {
            WinterOrnaments tree = new WinterOrnaments(count);
            if (tree.x.length != count || tree.y.length != count || !(tree.radius > 0))
                throw new AssertionError("Invalid size for " + count);
            for (int i = 0; i < count; i++) {
                float x = tree.x[i], y = tree.y[i];
                if (i < previous.x.length && (previous.x[i] != x || previous.y[i] != y))
                    throw new AssertionError("Slot moved: " + i);
                if (!(Math.abs(x) <= 176 && y >= 246 && y < 766))
                    throw new AssertionError("Outside tree: " + i);
                for (int j = 0; j < i; j++) {
                    float dx = x - tree.x[j], dy = y - tree.y[j];
                    if (dx*dx + dy*dy < 4 * tree.radius * tree.radius)
                        throw new AssertionError("Overlapping slots: " + i + ", " + j);
                }
            }
            previous = tree;
        }
    }
}
"""


class WinterOrnamentsTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK required")
    def test_growth_preserves_slots_and_spacing(self):
        with tempfile.TemporaryDirectory() as directory:
            source = pathlib.Path(directory) / "CheckWinter.java"
            source.write_text(CHECK, encoding="utf-8")
            subprocess.run(["javac", "-encoding", "UTF-8", "-d", directory, LAYOUT, source],
                           check=True)
            subprocess.run(["java", "-cp", directory, "cat.narezany.margyt.CheckWinter"],
                           check=True, timeout=15)
