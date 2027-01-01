"""Opt-in, per-user Windows logon task for the TMO observation supervisor.

Planning does not change Windows. Installation never uses schtasks /F.
"""
import csv
from dataclasses import dataclass
import hashlib
import io
from types import SimpleNamespace
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"
MARKER = "TMO-NEXT observation supervisor startup v1"
SID = re.compile(r"S-1-\d+(?:-\d+)+", re.IGNORECASE)
ET.register_namespace("", NS)


@dataclass(frozen=True)
class StartupPlan:
    executable: Path
    workspace: Path
    user_sid: str
    task_name: str
    xml: str


def _tag(name):
    return "{" + NS + "}" + name


def _child(parent, name, value=None, **attrs):
    node = ET.SubElement(parent, _tag(name), attrs)
    if value is not None:
        node.text = str(value)
    return node


def build_plan(executable, workspace, user_sid):
    exe, root = Path(executable), Path(workspace)
    if not exe.is_absolute() or not root.is_absolute():
        raise ValueError("Executable and workspace must be absolute paths")
    exe, root = exe.resolve(), root.resolve()
    if exe.name.casefold() != "tmo-next.exe":
        raise ValueError("Expected the packaged TMO-NEXT.exe")
    if not SID.fullmatch(user_sid):
        raise ValueError("Invalid Windows user SID")
    user_sid = user_sid.upper()
    key = hashlib.sha256((user_sid.upper() + "\\0" + str(root).casefold()).encode()).hexdigest()[:24]
    name = "TMO-NEXT-Observation-" + key
    task = ET.Element(_tag("Task"), {"version": "1.3"})
    info = _child(task, "RegistrationInfo")
    _child(info, "Description", MARKER + " | " + key)
    triggers = _child(task, "Triggers")
    trigger = _child(triggers, "LogonTrigger")
    _child(trigger, "Enabled", "true")
    _child(trigger, "UserId", user_sid)
    principals = _child(task, "Principals")
    principal = _child(principals, "Principal", id="Owner")
    _child(principal, "UserId", user_sid)
    _child(principal, "LogonType", "InteractiveToken")
    _child(principal, "RunLevel", "LeastPrivilege")
    settings = _child(task, "Settings")
    for k, v in (("MultipleInstancesPolicy", "IgnoreNew"),
                 ("DisallowStartIfOnBatteries", "false"), ("StopIfGoingOnBatteries", "false"),
                 ("StartWhenAvailable", "true"), ("Enabled", "true"),
                 ("ExecutionTimeLimit", "PT0S"), ("UseUnifiedSchedulingEngine", "true")):
        _child(settings, k, v)
    restart = _child(settings, "RestartOnFailure")
    _child(restart, "Interval", "PT1M")
    _child(restart, "Count", "3")
    actions = _child(task, "Actions", Context="Owner")
    action = _child(actions, "Exec")
    _child(action, "Command", str(exe))
    _child(action, "Arguments", subprocess.list2cmdline(
        ["--observation-supervisor", "--workspace", str(root)]))
    return StartupPlan(exe, root, user_sid.upper(), name, ET.tostring(task, encoding="unicode"))


def _one(node, path):
    values = node.findall("/".join(_tag(p) for p in path.split("/")))
    return values[0] if len(values) == 1 else None


def verify_owned(xml, plan, *, user_account=None):
    """Require the expected identity, single action/trigger and safety settings."""
    try:
        actual, expected = ET.fromstring(xml), ET.fromstring(plan.xml)
        if actual.tag != _tag("Task") or actual.attrib != expected.attrib:
            return False
        required = {"RegistrationInfo", "Triggers", "Principals", "Settings", "Actions"}
        if len(actual) != len(required) or {n.tag for n in actual} != {_tag(k) for k in required}:
            return False
        info = _one(actual, "RegistrationInfo")
        metadata = {"Description", "Author", "Date", "Version", "Documentation", "Source", "URI"}
        if (len({n.tag for n in info}) != len(info) or
                any(n.tag not in {_tag(k) for k in metadata} or len(n) for n in info)):
            return False
        uri = _one(actual, "RegistrationInfo/URI")
        if uri is not None and (uri.text or "").strip().casefold() != (chr(92) + plan.task_name).casefold():
            return False
        for section, item in (("Triggers", "LogonTrigger"), ("Principals", "Principal"),
                              ("Actions", "Exec")):
            parent = _one(actual, section)
            if parent is None or len(parent) != 1 or parent[0].tag != _tag(item):
                return False
        exec_node = _one(actual, "Actions/Exec")
        if {n.tag for n in exec_node} != {_tag("Command"), _tag("Arguments")} or len(exec_node) != 2:
            return False
        trigger = _one(actual, "Triggers/LogonTrigger")
        principal = _one(actual, "Principals/Principal")
        for node, required_fields, optional in (
                (trigger, {"UserId"}, {"Enabled"}),
                (principal, {"UserId", "LogonType"}, {"RunLevel"})):
            if node is None:
                return False
            tags = {n.tag for n in node}
            if len(tags) != len(node) or not {_tag(k) for k in required_fields} <= tags:
                return False
            if tags - {_tag(k) for k in required_fields | optional} or any(len(n) for n in node):
                return False
        settings = _one(actual, "Settings")
        if settings is None:
            return False
        defaults = {"AllowStartOnDemand": "true", "AllowHardTerminate": "true",
                    "RunOnlyIfNetworkAvailable": "false", "RunOnlyIfIdle": "false",
                    "WakeToRun": "false", "Hidden": "false", "UseUnifiedSchedulingEngine": "false",
                    "DisallowStartOnRemoteAppSession": "false"}
        declared = {n.tag for n in _one(expected, "Settings")}
        seen = set()
        for child in settings:
            if child.tag in seen:
                return False
            seen.add(child.tag)
            if child.tag in declared:
                if child.tag == _tag("RestartOnFailure"):
                    if (len(child) != 2 or {n.tag for n in child} != {_tag("Interval"), _tag("Count")}
                            or any(len(n) for n in child)):
                        return False
                elif len(child):
                    return False
                continue
            name = child.tag.removeprefix("{" + NS + "}")
            if name in defaults and not len(child) and (child.text or "").strip().lower() == defaults[name]:
                continue
            # Scheduler may emit default idle settings. They are inactive
            # because RunOnlyIfIdle must remain false.
            if name == "IdleSettings" and all(n.tag in {_tag("Duration"), _tag("WaitTimeout"),
                    _tag("StopOnIdleEnd"), _tag("RestartOnIdle")} for n in child):
                continue
            return False
        fields = ("RegistrationInfo/Description", "Triggers/LogonTrigger/UserId",
                  "Triggers/LogonTrigger/Enabled", "Principals/Principal/UserId",
                  "Principals/Principal/LogonType", "Principals/Principal/RunLevel",
                  "Actions/Exec/Command", "Actions/Exec/Arguments",
                  "Settings/MultipleInstancesPolicy", "Settings/ExecutionTimeLimit",
                  "Settings/Enabled", "Settings/StartWhenAvailable",
                  "Settings/DisallowStartIfOnBatteries", "Settings/StopIfGoingOnBatteries",
                  "Settings/UseUnifiedSchedulingEngine", "Settings/RestartOnFailure/Interval", "Settings/RestartOnFailure/Count")
        for field in fields:
            a, b = _one(actual, field), _one(expected, field)
            # These schema defaults may be omitted by Task Scheduler's
            # exported XML. Missing non-default settings still fail closed.
            implicit = {"Principals/Principal/RunLevel": "LeastPrivilege",
                        "Triggers/LogonTrigger/Enabled": "true",
                        "Settings/Enabled": "true",
                        "Settings/MultipleInstancesPolicy": "IgnoreNew"}
            if a is None and field in implicit:
                if b is None or (b.text or "").strip() != implicit[field]:
                    return False
                continue
            if a is None or b is None:
                return False
            value, expected_value = (a.text or "").strip(), (b.text or "").strip()
            if (field == "Triggers/LogonTrigger/UserId" and user_account
                    and value.casefold() == user_account.casefold()
                    and expected_value.upper() == plan.user_sid):
                continue
            if value != expected_value:
                return False
        a, b = _one(actual, "Actions"), _one(expected, "Actions")
        p, q = _one(actual, "Principals/Principal"), _one(expected, "Principals/Principal")
        return a.get("Context") == b.get("Context") and p.get("id") == q.get("id")
    except (ET.ParseError, ValueError, AttributeError):
        return False


def _run(args):
    if os.name != "nt":
        raise OSError("Windows Task Scheduler is available only on Windows")
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=30, check=False, creationflags=subprocess.CREATE_NO_WINDOW)
    def decode(data):
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
        if b"\x00" in data[:40]:
            return data.decode("utf-16-le", errors="replace")
        return data.decode("oem", errors="replace").lstrip("\ufeff")
    return SimpleNamespace(returncode=result.returncode, stdout=decode(result.stdout), stderr=decode(result.stderr))


def _system_tool(name):
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name)


def current_user_identity(runner=_run):
    result = runner([_system_tool("whoami.exe"), "/user", "/fo", "csv", "/nh"])
    if result.returncode:
        raise OSError("Unable to identify the current Windows user")
    rows = list(csv.reader(io.StringIO(result.stdout)))
    if len(rows) != 1 or len(rows[0]) < 2 or not SID.fullmatch(rows[0][1].strip()):
        raise ValueError("Unexpected whoami SID output")
    return rows[0][0].strip(), rows[0][1].strip().upper()


def current_user_sid(runner=_run):
    return current_user_identity(runner)[1]


def _existing_xml(plan, runner):
    tool = _system_tool("schtasks.exe")
    listing = runner([tool, "/Query", "/FO", "CSV", "/NH"])
    if listing.returncode:
        raise OSError("Unable to enumerate scheduled tasks")
    names = {row[0].lstrip("\\").casefold() for row in csv.reader(io.StringIO(listing.stdout)) if row}
    if plan.task_name.casefold() not in names:
        return None
    result = runner([tool, "/Query", "/TN", "\\" + plan.task_name, "/XML"])
    if result.returncode:
        raise OSError("Unable to inspect existing task")
    return result.stdout


def configure(plan, action="plan", confirm_owner_consent=False, runner=_run):
    if action not in {"plan", "install", "remove"}:
        raise ValueError("Unknown startup action")
    if action == "plan":
        return {"status": "PLANNED", "task_name": plan.task_name}
    if confirm_owner_consent is not True:
        raise PermissionError("Explicit owner consent is required")
    account, sid = current_user_identity(runner)
    if sid != plan.user_sid or not account:
        raise PermissionError("Task must belong to the current Windows user")
    existing = _existing_xml(plan, runner)
    if existing is not None and not verify_owned(existing, plan, user_account=account):
        raise PermissionError("Existing task does not match TMO ownership and configuration")
    tool = _system_tool("schtasks.exe")
    if action == "remove":
        if existing is None:
            return {"status": "ABSENT", "task_name": plan.task_name}
        result = runner([tool, "/Delete", "/TN", "\\" + plan.task_name, "/F"])
    else:
        if existing is not None:
            return {"status": "ALREADY_INSTALLED", "task_name": plan.task_name}
        if not plan.executable.is_file():
            raise FileNotFoundError(plan.executable)
        with tempfile.TemporaryDirectory(prefix="tmo-startup-") as tmp:
            xml_path = Path(tmp) / "task.xml"
            xml_path.write_text('<?xml version="1.0" encoding="utf-16"?>\n' + plan.xml, encoding="utf-16")
            result = runner([tool, "/Create", "/TN", "\\" + plan.task_name, "/XML", str(xml_path)])
    if result.returncode:
        raise OSError("Task Scheduler operation failed; no forced overwrite was requested")
    return {"status": "INSTALLED" if action == "install" else "REMOVED", "task_name": plan.task_name}
