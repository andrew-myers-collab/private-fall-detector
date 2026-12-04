import os
import re
import unittest

from tests.test_privacy import ROOT, imports

CORE = ("config.py", "signal.py", "rules.py", "state.py", "__init__.py")
WARNING = ("> **WARNING:** This is a hobby reference design, not a medical device and not a medical alert "
           "system. It can miss a fall and it can alarm when no fall happened. It calls no one; it only sounds "
           "a local alarm. Do not rely on it in place of a listed personal emergency response system or "
           "medical advice.")
CLAIMS = ["UL listed", "is listed", "is certified", "certified to", "complies with", "compliant", "meets UL",
          "approved", "guaranteed", "clinically", "FDA cleared"]


class PortabilityDocsTests(unittest.TestCase):
    def test_core_imports_only_math(self):
        for name in CORE:
            for mod in imports(os.path.join(ROOT, "falldetect", name)):
                self.assertTrue(mod == "math" or mod == "falldetect" or
                                mod in ("falldetect." + c[:-3] for c in CORE), "%s imports %s" % (name, mod))

    def test_firmware_compiles(self):
        for name in ("code.py", "accel.py"):
            path = os.path.join(ROOT, "firmware", name)
            with open(path, encoding="utf-8") as f:
                compile(f.read(), path, "exec")

    def test_readme_starts_with_warning(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            first = f.read().split("\n\n")[0]
        self.assertEqual(" ".join(first.split()), WARNING)

    def test_no_claim_phrases(self):
        md = []
        for d, dirs, files in os.walk(ROOT):
            dirs[:] = [x for x in dirs if not x.startswith(".")]
            md += [os.path.join(d, f) for f in files if f.endswith(".md")]
        self.assertTrue(md)
        for path in md:
            with open(path, encoding="utf-8") as f:
                text = "\n".join(line for line in f.read().splitlines() if "WARNING" not in line)
            for phrase in CLAIMS:
                self.assertIsNone(re.search(re.escape(phrase), text, re.IGNORECASE), "%s: %s" % (path, phrase))


if __name__ == "__main__":
    unittest.main()
