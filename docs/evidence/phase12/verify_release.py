import hashlib,json,os,subprocess
from pathlib import Path
from datetime import datetime,timezone
e=Path("docs/evidence/phase12")
r=json.loads((e/"build-provenance.json").read_text(encoding="utf-8"))
base=Path(r["package_location"])
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
def git(*a): return subprocess.check_output(["git",*a],text=True).strip()
items=json.loads((e/"package-inventory.json").read_text(encoding="utf-8"))
expected={x["path"] for x in items}
actual={p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
bad=[x["path"] for x in items if not (base/x["path"]).is_file() or (base/x["path"]).stat().st_size!=x["size"] or sha(base/x["path"])!=x["sha256"]]
checks={"source_tree_matches":git("rev-parse",r["source_commit"]+"^{tree}")==r["source_git_tree"],"build_clean":not r["build_manifest"]["working_tree_dirty_before"] and not r["build_manifest"]["working_tree_dirty_after"],"build_commit_unchanged":r["build_manifest"]["source_commit"]==r["build_manifest"]["source_commit_after"],"exe_hash_matches":sha(base/"TMO-NEXT.exe")==r["build_manifest"]["executable_sha256"],"inventory_hash_matches":sha(e/"package-inventory.json")==r["package_inventory_sha256"],"all_package_files_match":not bad and expected==actual,"smoke_pass":r["packaged_smoke"]["status"]=="PASS","build_log_hash_matches":sha(e/"build.log")==r["build_log_sha256"],"source_unchanged_since_build":not subprocess.check_output(["git","diff",r["source_commit"],"--","src","scripts","pyproject.toml"],text=True).strip()}
out={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"checks":checks,"mismatched_files":bad,"inventory_count":len(items),"status":"PASS" if all(checks.values()) else "FAIL"}
(e/"release-verification.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
print(json.dumps(out,indent=2))
