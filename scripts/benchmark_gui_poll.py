import os,sqlite3,tempfile,shutil,time,json,tracemalloc,statistics
from pathlib import Path
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.gui.v5_workspace import FilesystemWorkspace
import argparse
parser=argparse.ArgumentParser(description="Measure GUI polling against an isolated SQLite backup and artifact copy")
parser.add_argument("--workspace",required=True,type=Path)
parser.add_argument("--capture-id",required=True)
args=parser.parse_args()
cid=args.capture_id
live=args.workspace.resolve()
root=Path(tempfile.mkdtemp(prefix="tmo-gui-audit-"))
src=sqlite3.connect((live/"tmo.sqlite3").as_uri()+"?mode=ro",uri=True)
dst=sqlite3.connect(root/"tmo.sqlite3"); src.backup(dst); dst.close(); src.close()
folder=next((live/"captures").rglob(cid))
dest=root/folder.relative_to(live); shutil.copytree(folder,dest)
stats={}
def wrap(obj,name,label):
 orig=getattr(obj,name)
 def timed(*a,**kw):
  t=time.perf_counter()
  try:return orig(*a,**kw)
  finally:stats.setdefault(label,[]).append((time.perf_counter()-t)*1000)
 setattr(obj,name,timed)
app=QApplication([])
store=SQLiteEventStore(root/"tmo.sqlite3")
wrap(store,"list_events","sqlite_list_events")
p=CapturePipeline(store,root)
wrap(p,"poll_schedule","poll_schedule")
wrap(p,"events","pipeline_events")
w=FilesystemWorkspace(p); w.timer.stop(); w.show(); app.processEvents()
wrap(w,"update_storage","update_storage")
wrap(w,"select_file","select_file")
wrap(w,"poll","gui_poll")
index=w.model.index(str(dest/"projection"/"projection.png"))
print("index valid",index.isValid(),flush=True)
tracemalloc.start()
last=[time.perf_counter()]; delays=[]; count=[0]
def heartbeat():
 now=time.perf_counter(); delays.append(max(0,(now-last[0])*1000-50)); last[0]=now
def exercise():
 w.select_file(index)
 w.poll()
 count[0]+=1
 if count[0]<5: QTimer.singleShot(150,exercise)
 else: QTimer.singleShot(100,app.quit)
timer=QTimer(); timer.timeout.connect(heartbeat); timer.start(50)
QTimer.singleShot(100,exercise)
app.exec()
timer.stop(); peak=tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
w.close()
out={"workspace_copy":str(root),"samples_ms":{k:{"n":len(v),"max":round(max(v),2),"mean":round(statistics.mean(v),2)} for k,v in stats.items()},"max_heartbeat_delay_ms":round(max(delays,default=0),2),"python_peak_bytes":peak}
print(json.dumps(out,indent=2),flush=True)

