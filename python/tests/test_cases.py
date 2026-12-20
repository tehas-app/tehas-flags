import json
import unittest
from dataclasses import asdict
from pathlib import Path

from tehas_flags import Flags, MalformedFlags, Registry

DOC = json.loads((Path(__file__).resolve().parents[2] / "cases" / "cases.json").read_text())
REG = Registry.from_json(DOC["registry"])


class Cases(unittest.TestCase):
    def test_shared_cases(self):
        for c in DOC["cases"]:
            with self.subTest(c["name"]):
                if "malformed" in c:
                    with self.assertRaises(MalformedFlags) as e:
                        Flags.from_setting(c["setting"], REG, c.get("build", "release"))
                    self.assertEqual(str(e.exception), c["malformed"])
                    continue
                flags, warnings = Flags.from_setting(c["setting"], REG, c.get("build", "release"))
                for name, value in c["flags"].items():
                    self.assertIs(flags.on(name), value, name)
                self.assertEqual([asdict(s) for s in flags.set()], c["set"])
                self.assertEqual(warnings, c["warnings"])

    def test_unknown_name_is_a_bug(self):
        flags, _ = Flags.from_setting(None, REG)
        for name in ("nope", "fast-sync"):  # a shipped feature has no flag to read
            with self.assertRaises(KeyError):
                flags.on(name)


if __name__ == "__main__":
    unittest.main()
