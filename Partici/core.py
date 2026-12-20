import json
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if HERE.name in ("lite-filters-runtime","lite-vk-runtime") else HERE

class Limits:
    """Учёт обработанных профилей без жёсткого лимита."""
    def __init__(self, path=ROOT/"vk_limits.json"):
        self.path = path
        self.data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}

    def recent(self, pid):
        return [t for t in self.data.get(pid, {}).get("timestamps", []) if t > time.time()-43200]

    def save(self, pid, reserve=False):
        stamps = self.recent(pid)
        if reserve:
            stamps.append(time.time())
        self.data[pid] = dict(processed=True, count=len(stamps), timestamps=stamps)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

class Cancelled(Exception):
    pass

def pause(event, delay=0):
    if event.wait(delay):
        raise Cancelled()
