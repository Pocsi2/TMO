"""Workspace metadata publication and bounded verified image reading."""
import json
import os
from pathlib import Path
import tempfile


def publish_metadata(path, document):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=".metadata-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def workspace_root():
    configured = os.environ.get("TMO_WORKSPACE")
    return Path(configured).expanduser().resolve() if configured else (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TMO").resolve()
