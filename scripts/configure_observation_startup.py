"""Plan or explicitly configure the current user's TMO logon task."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tmo.infrastructure.observation_startup import build_plan, configure, current_user_sid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", required=True, type=Path, help="Absolute packaged TMO-NEXT.exe")
    parser.add_argument("--workspace", required=True, type=Path, help="Absolute TMO workspace")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--install", action="store_true")
    actions.add_argument("--remove", action="store_true")
    parser.add_argument("--confirm-owner-consent", action="store_true")
    args = parser.parse_args()
    action = "install" if args.install else "remove" if args.remove else "plan"
    plan = build_plan(args.executable, args.workspace, current_user_sid())
    result = configure(plan, action, args.confirm_owner_consent)
    if action == "plan":
        result["xml"] = plan.xml
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
