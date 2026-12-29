"""Автономные проверки. Все изменения ограничены временным каталогом."""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "install.py"
spec = importlib.util.spec_from_file_location("install", SCRIPT)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

PLAN = "\n".join(f"{action} {name} ({version} local-deb [amd64])"
                 for action in ("Inst", "Conf")
                 for name, (_, version, _) in app.PACKAGES.items())


class Conditions(unittest.TestCase):
    def test_ubuntu_and_architecture(self):
        for distro, release, arch, deb in [
            ("ubuntu", "26.04", "x86_64", "amd64"),
            ("ubuntu", "24.04", "x86_64", "amd64"),
            ("debian", "26.04", "x86_64", "amd64"),
            ("ubuntu", "26.04", "aarch64", "amd64"),
            ("ubuntu", "26.04", "x86_64", "i386"),
        ]:
            with self.subTest(os=distro, release=release, arch=arch, deb=deb), \
                    patch.object(app.platform, "freedesktop_os_release",
                                 return_value={"ID": distro, "VERSION_ID": release}), \
                    patch.object(app.platform, "machine", return_value=arch), \
                    patch.object(app, "output", return_value=deb):
                if (distro, release, arch, deb) == ("ubuntu", "26.04", "x86_64", "amd64"):
                    app.check_system()
                else:
                    with self.assertRaises(RuntimeError):
                        app.check_system()

    def test_absent_package(self):
        for code, out, err in [(0, "un ||", ""), (1, "", "no packages found matching example")]:
            result = subprocess.CompletedProcess([], code, out, err)
            with patch.object(app.subprocess, "run", return_value=result):
                self.assertIsNone(app.state("example"))

    def test_foreign_and_partial_installations(self):
        for status in ("rc |4.1.0-478|amd64", "ii |1.0|amd64", "iU |4.1.0-478|amd64"):
            with patch.object(app, "state", return_value=status), self.assertRaises(RuntimeError):
                app.installed()

    def test_wrong_edition(self):
        with patch.object(app, "state", return_value="ii |4.1.0-478|amd64"), \
                patch.object(app, "output", return_value="Version 4.1.0-478 (KC3)"), \
                self.assertRaises(RuntimeError):
            app.installed()

    def test_repeat_does_not_install(self):
        with patch.object(app.sys, "argv", ["install.py", "--install"]), \
                patch.dict(app.os.environ), patch.object(app.os, "geteuid", return_value=1000), \
                patch.object(app, "check_system"), patch.object(app, "check_settings"), \
                patch.object(app, "state", return_value="ii |4.1.0-478|amd64"), \
                patch.object(app, "output", return_value="Version 4.1.0-478 (KC1)"), \
                patch.object(app, "prepare") as prepare, patch.object(app, "install") as install:
            app.main()
            prepare.assert_not_called()
            install.assert_not_called()

    def test_plan(self):
        app.check_plan(PLAN)
        for plan in ("", PLAN + "\nRemv example [1]", PLAN + "\nPurg example [1]",
                     PLAN + "\nInst extra (1 repo [amd64])",
                     PLAN + "\nConf extra (1 repo [amd64])",
                     PLAN.replace("Inst cts ", "Inst cts [1] "),
                     PLAN.replace("4.1.0-478", "4.1.0-479")):
            with self.subTest(plan=plan), self.assertRaises(RuntimeError):
                app.check_plan(plan)

    def test_corrupt_image(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, "run") as run:
            path = Path(directory) / "bad.iso"
            path.write_bytes(b"incomplete")
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                app.prepare(Path(directory), None, path)
            run.assert_not_called()


class Settings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name in ("RULE", "SYSCTL", "CORE"):
            self.enterContext(patch.object(app, name, root / name))
        self.enterContext(patch.object(app, "run", side_effect=self.unlink))
        app.CORE.write_bytes(b"before")

    def unlink(self, *args):
        self.assertIn(args, [("sudo", "unlink", app.RULE), ("sudo", "unlink", app.SYSCTL)])
        args[-1].unlink()

    def test_restore_exact_match(self):
        app.RULE.symlink_to(app.TARGET)
        app.SYSCTL.write_bytes(app.LINE)
        app.restore(b"before")
        self.assertFalse(app.RULE.is_symlink())
        self.assertFalse(app.SYSCTL.exists())

    def test_keep_existing_content(self):
        app.RULE.symlink_to("other")
        app.SYSCTL.write_bytes(app.LINE + b"# other\n")
        with self.assertRaises(RuntimeError):
            app.restore(b"before")
        self.assertTrue(app.RULE.is_symlink())
        self.assertEqual(app.SYSCTL.read_bytes(), app.LINE + b"# other\n")

    def test_keep_symlink(self):
        app.CORE.write_bytes(app.LINE)
        app.SYSCTL.symlink_to(app.CORE)
        with self.assertRaises(RuntimeError):
            app.restore(app.LINE)
        self.assertTrue(app.SYSCTL.is_symlink())

    def test_changed_core_parameter(self):
        with self.assertRaises(RuntimeError):
            app.restore(b"different")

    def test_inaccessible_rules(self):
        with patch.object(app.os, "access", return_value=False), self.assertRaises(RuntimeError):
            app.check_settings()


if __name__ == "__main__":
    unittest.main()
