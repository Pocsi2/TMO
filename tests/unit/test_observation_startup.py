"""Plan-only tests. All Windows command execution is replaced by a fake runner."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET

from tmo.infrastructure.observation_startup import (
    NS, build_plan, configure, current_user_sid, verify_owned,
)


class StartupPlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.exe = self.root / "Program Files" / "TMO-NEXT.exe"
        self.exe.parent.mkdir()
        self.exe.write_bytes(b"test executable placeholder")
        self.workspace = self.root / "Workspace With Spaces"
        self.sid = "S-1-5-21-123-456-789-1001"
        self.plan = build_plan(self.exe, self.workspace, self.sid)
        self.calls = []
        self.existing = None
        self.created_xml = None

    def runner(self, args):
        self.calls.append(args)
        if args[0].lower().endswith("whoami.exe"):
            output = '"DOMAIN\\user","' + self.sid + '"\n'
        elif "/Query" in args and "/FO" in args:
            output = ('"\\' + self.plan.task_name + '","N/A"\n') if self.existing else ""
        elif "/Query" in args and "/XML" in args:
            output = self.existing
        elif "/Create" in args:
            self.created_xml = Path(args[args.index("/XML") + 1]).read_text(encoding="utf-16")
            output = ""
        elif "/Delete" in args:
            output = ""
        else:
            raise AssertionError("Unexpected command: " + repr(args))
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    def test_plan_is_read_only_and_requires_explicit_consent(self):
        self.assertEqual(configure(self.plan, runner=self.runner)["status"], "PLANNED")
        self.assertEqual(self.calls, [])
        for action in ("install", "remove"):
            with self.assertRaises(PermissionError):
                configure(self.plan, action, runner=self.runner)
        self.assertEqual(self.calls, [])

    def test_xml_is_per_user_interactive_and_uses_quoted_supervisor(self):
        xml = ET.fromstring(self.plan.xml)
        ns = {"t": NS}
        def value(path):
            return xml.findtext(path, namespaces=ns)
        self.assertEqual(value("t:Triggers/t:LogonTrigger/t:UserId"), self.sid)
        self.assertEqual(value("t:Principals/t:Principal/t:UserId"), self.sid)
        self.assertEqual(value("t:Principals/t:Principal/t:LogonType"), "InteractiveToken")
        self.assertEqual(value("t:Principals/t:Principal/t:RunLevel"), "LeastPrivilege")
        self.assertEqual(value("t:Actions/t:Exec/t:Command"), str(self.exe.resolve()))
        self.assertEqual(value("t:Actions/t:Exec/t:Arguments"), subprocess.list2cmdline(
            ["--observation-supervisor", "--workspace", str(self.workspace.resolve())]))
        self.assertEqual(value("t:Settings/t:MultipleInstancesPolicy"), "IgnoreNew")
        self.assertEqual(value("t:Settings/t:RestartOnFailure/t:Count"), "3")
        self.assertTrue(verify_owned(self.plan.xml, self.plan))

    def test_install_is_not_forced_and_repeat_is_idempotent(self):
        result = configure(self.plan, "install", True, self.runner)
        self.assertEqual(result["status"], "INSTALLED")
        self.assertIn("<?xml", self.created_xml)
        create = next(args for args in self.calls if "/Create" in args)
        self.assertNotIn("/F", create)
        self.assertTrue(verify_owned(self.created_xml, self.plan))
        self.existing = self.created_xml
        self.calls.clear()
        self.assertEqual(configure(self.plan, "install", True, self.runner)["status"], "ALREADY_INSTALLED")
        self.assertFalse(any("/Create" in args for args in self.calls))
        self.assertEqual(configure(self.plan, "remove", True, self.runner)["status"], "REMOVED")

    def test_foreign_task_or_wrong_user_is_never_overwritten_or_removed(self):
        self.existing = self.plan.xml.replace("--observation-supervisor", "--observation-worker")
        for action in ("install", "remove"):
            with self.assertRaises(PermissionError):
                configure(self.plan, action, True, self.runner)
        self.assertFalse(any("/Create" in args or "/Delete" in args for args in self.calls))
        other = build_plan(self.exe, self.workspace, "S-1-5-21-123-456-789-1002")
        self.calls.clear()
        with self.assertRaises(PermissionError):
            configure(other, "install", True, self.runner)
        self.assertFalse(any("/Create" in args or "/Delete" in args for args in self.calls))

    def test_extra_action_and_invalid_paths_are_rejected(self):
        foreign = self.plan.xml.replace("</Actions>", "<Exec><Command>other.exe</Command></Exec></Actions>")
        self.assertFalse(verify_owned(foreign, self.plan))
        self.assertFalse(verify_owned("<invalid", self.plan))
        with self.assertRaises(ValueError):
            build_plan("TMO-NEXT.exe", self.workspace, self.sid)
        with self.assertRaises(ValueError):
            build_plan(self.exe, self.workspace, "not-a-sid")
        with self.assertRaises(ValueError):
            build_plan(self.root / "other.exe", self.workspace, self.sid)

    def test_changed_execution_and_safety_fields_are_not_owned(self):
        ns = {"t": NS}
        additions = (
            ("t:Actions/t:Exec", "WorkingDirectory", str(self.root)),
            ("t:Triggers/t:LogonTrigger", "StartBoundary", "2030-01-01T00:00:00"),
            ("t:Triggers/t:LogonTrigger", "Delay", "PT1H"),
        )
        for parent, field, value in additions:
            with self.subTest(field=field):
                xml = ET.fromstring(self.plan.xml)
                ET.SubElement(xml.find(parent, ns), "{" + NS + "}" + field).text = value
                self.assertFalse(verify_owned(ET.tostring(xml, encoding="unicode"), self.plan))
        changes = (
            ("t:Settings/t:Enabled", "false"),
            ("t:Settings/t:DisallowStartIfOnBatteries", "true"),
            ("t:Settings/t:StopIfGoingOnBatteries", "true"),
            ("t:Settings/t:StartWhenAvailable", "false"),
            ("t:Settings/t:MultipleInstancesPolicy", "Parallel"),
            ("t:Triggers/t:LogonTrigger/t:Enabled", "false"),
        )
        for field, value in changes:
            with self.subTest(field=field):
                xml = ET.fromstring(self.plan.xml)
                xml.find(field, ns).text = value
                altered = ET.tostring(xml, encoding="unicode")
                self.assertFalse(verify_owned(altered, self.plan))
                self.existing = altered
                with self.assertRaises(PermissionError):
                    configure(self.plan, "remove", True, self.runner)
                self.assertFalse(any("/Delete" in args for args in self.calls))

    def test_windows_export_normalization_is_bound_to_current_account(self):
        ns = {"t": NS}
        xml = ET.fromstring(self.plan.xml)
        xml.find("t:Triggers/t:LogonTrigger/t:UserId", ns).text = "HOST\\owner"
        principal = xml.find("t:Principals/t:Principal", ns)
        principal.remove(principal.find("t:RunLevel", ns))
        info = xml.find("t:RegistrationInfo", ns)
        ET.SubElement(info, "{" + NS + "}URI").text = chr(92) + self.plan.task_name
        exported = ET.tostring(xml, encoding="unicode")
        self.assertTrue(verify_owned(exported, self.plan, user_account="HOST\\owner"))
        self.assertFalse(verify_owned(exported, self.plan, user_account="HOST\\other"))
        info.find("t:URI", ns).text = chr(92) + "OtherTask"
        self.assertFalse(verify_owned(ET.tostring(xml, encoding="unicode"), self.plan,
                                      user_account="HOST\\owner"))

    def test_sid_parser_uses_current_user_and_rejects_bad_output(self):
        self.assertEqual(current_user_sid(self.runner), self.sid)
        with self.assertRaises(ValueError):
            current_user_sid(lambda _: SimpleNamespace(returncode=0, stdout="unexpected"))
        with self.assertRaises(OSError):
            current_user_sid(lambda _: SimpleNamespace(returncode=1, stdout=""))


if __name__ == "__main__":
    unittest.main()
