import ast
import contextlib
import io
import os
import tempfile
import unittest

from falldetect.cli import main
from falldetect.state import EventLog
from falldetect.synth import generate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORBIDDEN = {"socket", "urllib", "http", "wifi", "socketpool", "_bleio", "ssl"}


def py_files():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x != "__pycache__"]
        yield from (os.path.join(d, f) for f in files if f.endswith(".py"))


def imports(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


class PrivacyTests(unittest.TestCase):
    def test_prv001_no_network_imports(self):
        for path in py_files():
            for name in imports(path):
                self.assertNotIn(name.split(".")[0], FORBIDDEN, path)

    def test_prv002_firmware_never_writes(self):
        for name in ("code.py", "accel.py"):
            with open(os.path.join(ROOT, "firmware", name), encoding="utf-8") as f:
                src = f.read()
            self.assertNotIn("storage.remount", src)
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
                    modes = [a for a in node.args[1:2]] + [k.value for k in node.keywords if k.arg == "mode"]
                    for m in modes:
                        self.assertFalse(isinstance(m, ast.Constant) and set(str(m.value)) & set("wax+"), name)
                        self.assertIsInstance(m, ast.Constant, "open() mode must be a literal")

    def test_prv003_log_cap_and_fields(self):
        log = EventLog()
        for k in range(60):
            log.add({"t_s": k, "id": "FALL", "peak_g": 4.0, "angle_deg": 85.0, "sd_g": 0.02, "ax": 1.0})
        self.assertEqual(len(log.items), 50)
        self.assertEqual(log.items[0]["t_s"], 10)
        self.assertEqual(set(log.items[-1]), {"t_s", "id", "peak_g", "angle_deg"})

    def test_prv004_no_output_without_o(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as work:
            generate(src)
            csv_path = os.path.join(src, "fall_forward.csv")
            old = os.getcwd()
            os.chdir(work)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    main(["analyze", csv_path, "--format", "json"])
                    self.assertEqual(os.listdir(work), [])
                    main(["analyze", csv_path, "-o", "report.txt"])
                self.assertEqual(os.listdir(work), ["report.txt"])
            finally:
                os.chdir(old)

    def test_generated_columns(self):
        with tempfile.TemporaryDirectory() as d:
            for name in generate(d):
                with open(os.path.join(d, name)) as f:
                    self.assertEqual(f.readline().strip(), "t_s,ax,ay,az,button", name)


if __name__ == "__main__":
    unittest.main()
