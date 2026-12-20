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
        self.assertEqual([f["name"] for f in rec["features"]], ["fast-sync", "new-board", "old-api", "opt-in-export"])

    def test_the_generated_files_are_current(self):
        status, _, err = run("generate", "--record", str(EXAMPLE),
                             "--rust", str(ROOT / "rust/tests/support/example_features.rs"),
                             "--js", str(ROOT / "js/test/example_features.js"),
                             "--python", str(ROOT / "python/tests/example_features.py"), "--check")
        self.assertEqual(status, 0, err)

    def test_the_generated_python_reads(self):
        from tests.example_features import FEATURE, REGISTRY
        flags, _ = Flags.from_setting({FEATURE.OPT_IN_EXPORT: True}, REGISTRY)
        self.assertTrue(flags.on(FEATURE.OPT_IN_EXPORT))
        self.assertFalse(hasattr(FEATURE, "FAST_SYNC"))  # shipped: nothing to read

    def refused(self, text, words):
        self.write(text)
        with self.assertRaises(RecordError) as e:
            load(self.record)
        self.assertIn(words, str(e.exception))

    def test_rules(self):
        base = '[features.x]\ndescription = "d"\nadded = 2026-12-01\n'
        self.refused(base + 'state = "shipped"\nflavour = 1\n', "unknown keys flavour")
        self.refused(base + 'state = "beta"\n', "state must be one of")
        for key in ("default = true", "default = false", "seam = false"):  # the state says whether it is on
            self.refused(base + f'state = "shipped"\n{key}\n', "unknown keys")
        for state in ("building", "experimental"):
            self.refused(base + f'state = "{state}"\n', "needs retire-by")
            self.refused(base + f'state = "{state}"\nretire-by = 2027-06-01\n', "say why")
        self.refused(base + 'state = "shipped"\nretire-by = 2027-01-01\n', "belong to an unfinished")
        self.refused(base + 'state = "retiring"\n', "names the major")
        self.refused(base + 'state = "retired"\n', "state must be one of")
        self.refused(base + 'state = "shipped"\n[ratchet]\non-by-default = 1\n', "unknown tables ratchet")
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
        self.refused(entry("x", '"a:old"').replace("building", "experimental"), "replaces nothing")

    def test_an_overdue_unfinished_feature_fails_check(self):
        status, _, err = run("check", "--record", str(self.record), "--today", "2027-03-02")
        self.assertEqual(status, 1)
        self.assertIn("past its retire-by", err)
        self.assertEqual(run("check", "--record", str(self.record), "--today", "2027-03-01")[0], 0)

    def feature(self, name):
        return next(f for f in load(self.record)["features"] if f["name"] == name)

    def test_the_life_of_a_feature(self):
        src = self.dir / "src"
        src.mkdir()
        code = src / "board.py"
        code.write_text("if flags.on(FEATURE.NEW_BOARD):\n    new()\nelse:\n    old()\n")
        r = str(self.record)
        self.assertEqual(run("experiment", "new-board", "--record", r)[0], 0)
        self.assertEqual((self.feature("new-board")["state"], str(self.feature("new-board")["retire-by"])),
                         ("experimental", "2027-03-01"))
        self.assertEqual(run("experiment", "new-board", "--record", r)[0], 1)

        before = self.record.read_text()
        status, _, err = run("ship", "new-board", "--record", r, str(src))
        self.assertEqual(status, 1)  # the flag goes before the feature ships
        self.assertIn("board.py:1", err)
        self.assertEqual(self.record.read_text(), before)
        status, out, _ = run("uses", "new-board", str(src))
        self.assertEqual(status, 1)
        self.assertIn("NEW_BOARD", out)

        code.write_text("new()\n")
        self.assertEqual(run("uses", "new-board", str(src))[0], 0)
        self.assertEqual(run("ship", "new-board", "--record", r, str(src))[0], 0)
        self.assertEqual(self.feature("new-board")["state"], "shipped")
        self.assertNotIn("retire-by", self.feature("new-board"))
        self.assertEqual(run("ship", "new-board", "--record", r, str(src))[0], 1)

        self.assertEqual(run("retiring", "new-board", "--removal", "3.0.0", "--record", r)[0], 0)
        self.assertEqual(run("remove", "new-board", "--release", "3.0.0", "--record", r, str(src))[0], 0)
        rec = load(self.record)
        self.assertNotIn("new-board", [f["name"] for f in rec["features"]])
        self.assertEqual(rec["removed"]["new-board"], "3.0.0")

    def test_a_dropped_feature_is_removed_once_unused(self):
        src = self.dir / "src"
        src.mkdir()
        (src / "x.rs").write_text("flags.is(Feature::OptInExport)\n")
        args = ("remove", "opt-in-export", "--release", "2.6.0", "--record", str(self.record), str(src))
        self.assertEqual(run(*args)[0], 1)
        (src / "x.rs").write_text("\n")
        self.assertEqual(run(*args)[0], 0)

    def test_retiring_needs_shipped(self):
        status, _, err = run("retiring", "new-board", "--removal", "3.0.0", "--record", str(self.record))
        self.assertEqual(status, 1)
        self.assertIn("not shipped", err)

    def test_uses_skips_generated_files(self):
        (self.dir / "gen.rs").write_text("// Generated by tehas_flags from .tehas/features.toml. Do not edit.\nNewBoard\n")
        self.assertEqual(run("uses", "new-board", str(self.dir))[0], 0)


if __name__ == "__main__":
    unittest.main()
