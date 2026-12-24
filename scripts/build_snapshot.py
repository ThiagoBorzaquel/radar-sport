#!/usr/bin/env python3
"""Roda collect_data() e grava out/data.json. Seção que falhou agora reaproveita a última boa;
se NADA respondeu, sai com erro e o snapshot anterior continua valendo."""
import datetime as dt, json, os, sys, urllib.request
sys.path.insert(0, os.getcwd())
from scripts.update import collect_data
def previous():
    try:
        u = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', '')}/data/data.json"
        return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "radar-bot"}), timeout=20).read())
    except Exception as e:
        print("sem snapshot anterior:", e); return {}
new, old, stale = collect_data(), previous(), []
SKIP = ("updated", "stale", "leagues")
for k, v in list(new.items()):
    if k not in SKIP and not v and old.get(k): new[k] = old[k]; stale.append(k)
if not any(v for k, v in new.items() if k not in SKIP): sys.exit("nenhuma fonte respondeu; mantendo o snapshot anterior")
new["updated"] = new.get("updated") or dt.datetime.now(dt.timezone.utc).isoformat(); new["stale"] = stale
os.makedirs("out", exist_ok=True)
json.dump(new, open("out/data.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("ok:", {k: (len(v) if hasattr(v, "__len__") else v) for k, v in new.items()}, "| reaproveitadas:", stale)
