import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tehas_flags import Flags
from tehas_flags.record import RecordError, load, main

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "example" / ".tehas" / "features.toml"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


class Record(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.record = self.dir / ".tehas" / "features.toml"
        self.record.parent.mkdir()
        shutil.copy(EXAMPLE, self.record)

    def write(self, text):
        self.record.write_text(text)

    def test_the_example_holds(self):
        rec = load(EXAMPLE)
        self.assertEqual([f["name"] for f in rec["features"]], ["fast-sync", "new-board", "old-api", "telemetry"])

    def test_the_generated_files_are_current(self):
        status, _, err = run("generate", "--record", str(EXAMPLE),
                             "--rust", str(ROOT / "rust/tests/support/example_features.rs"),
                             "--js", str(ROOT / "js/test/example_features.js"),
                             "--python", str(ROOT / "python/tests/example_features.py"), "--check")
        self.assertEqual(status, 0, err)

    def test_the_generated_python_reads(self):
        from tests.example_features import FEATURE, REGISTRY
        flags, _ = Flags.from_setting({FEATURE.TELEMETRY: False}, REGISTRY)
        self.assertFalse(flags.on(FEATURE.TELEMETRY))
        self.assertTrue(flags.on(FEATURE.FAST_SYNC))

    def refused(self, text, words):
        self.write(text)
        with self.assertRaises(RecordError) as e:
            load(self.record)
        self.assertIn(words, str(e.exception))

    def test_rules(self):
        base = '[features.x]\ndescription = "d"\nadded = 2026-12-01\n'
        self.refused(base + 'state = "shipped"\nflavour = 1\n', "unknown keys flavour")
        self.refused(base + 'state = "beta"\n', "state must be one of")
        self.refused(base + 'state = "building"\ndefault = true\nretire-by = 2027-01-01\n', "off by default")
        self.refused(base + 'state = "building"\n', "needs retire-by")
        self.refused(base + 'state = "building"\nretire-by = 2027-06-01\n', "say why")
        self.refused(base + 'state = "building"\nretire-by = 2027-01-01\nseam = false\n', "has its seam")
        self.refused(base + 'state = "shipped"\nretire-by = 2027-01-01\n', "belong to a building")
        self.refused(base + 'state = "retiring"\n', "names the major")
        self.refused(base + 'state = "retired"\n', "fixed value")
        self.refused(base + 'state = "shipped"\nseam = false\n', "the ratchet allows 0")
        self.refused(base + 'state = "shipped"\n[removed]\nx = "1.0.0"\n', "both a feature and removed")
        self.refused('[features.Bad_Name]\nstate = "shipped"\ndescription = "d"\nadded = 2026-12-01\n', "kebab-case")

    def test_replaces_names_the_old_parts_feature(self):
        def entry(name, replaces):
            return (f'[features.{name}]\nstate = "building"\ndescription = "d"\nadded = 2026-12-01\n'
                    f'retire-by = 2027-01-01\nreplaces = {replaces}\n')
        self.write(entry("x", '"old-part:web-router"') + entry("y", '"other-part:web-files"'))
        self.assertEqual([f["replaces"] for f in load(self.record)["features"]],
                         ["old-part:web-router", "other-part:web-files"])
        for wrong in ('"web-router"', '"a:b:c"', '":web"', '"old-part:"', '"Tehas:web"', '""', "1", '["a:b"]',
                      '"a:b\\n"'):
            self.refused(entry("x", wrong), "replaces is <repository>:<feature>")
        self.refused(entry("x", '"a:old"') + entry("y", '"a:old"'), "x and y both replace a:old")

    def test_overdue_building_feature_fails_check(self):
        status, _, err = run("check", "--record", str(self.record), "--today", "2027-03-02")
        self.assertEqual(status, 1)
        self.assertIn("past its retire-by", err)
        self.assertEqual(run("check", "--record", str(self.record), "--today", "2027-03-01")[0], 0)

    def test_the_life_of_a_feature(self):
        src = self.dir / "src"
        src.mkdir()
        code = src / "board.py"
        code.write_text("if flags.on(FEATURE.NEW_BOARD):\n    new()\nelse:\n    old()\n")
        r = str(self.record)
        self.assertEqual(run("ship", "new-board", "--record", r)[0], 0)
        f = next(f for f in load(self.record)["features"] if f["name"] == "new-board")
        self.assertEqual((f["state"], f["default"]), ("shipped", True))
        self.assertNotIn("retire-by", f)

        self.assertEqual(run("retire", "new-board", "--record", r)[0], 0)
        f = next(f for f in load(self.record)["features"] if f["name"] == "new-board")
        self.assertEqual((f["state"], f["default"]), ("retired", True))

        status, _, err = run("remove", "new-board", "--release", "2.6.0", "--record", r, str(src))
        self.assertEqual(status, 1)
        self.assertIn("board.py:1", err)

        status, out, _ = run("uses", "new-board", str(src))
        self.assertEqual(status, 1)
        self.assertIn("NEW_BOARD", out)

        code.write_text("new()\n")
        self.assertEqual(run("uses", "new-board", str(src))[0], 0)
        self.assertEqual(run("remove", "new-board", "--release", "2.6.0", "--record", r, str(src))[0], 0)
        rec = load(self.record)
        self.assertNotIn("new-board", [f["name"] for f in rec["features"]])
        self.assertEqual(rec["removed"]["new-board"], "2.6.0")

    def test_retiring_needs_shipped(self):
        status, _, err = run("retiring", "new-board", "--removal", "3.0.0", "--record", str(self.record))
        self.assertEqual(status, 1)
        self.assertIn("not shipped", err)

    def test_uses_skips_generated_files(self):
        (self.dir / "gen.rs").write_text("// Generated by tehas_flags from .tehas/features.toml. Do not edit.\nNewBoard\n")
        self.assertEqual(run("uses", "new-board", str(self.dir))[0], 0)


if __name__ == "__main__":
    unittest.main()
