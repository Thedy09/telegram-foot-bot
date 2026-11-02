"""À lancer APRÈS déploiement des pages (la clé doit être servie sur https://betandwin.onrender.com/<clé>.txt)."""
import json, pathlib, sys, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.data.promo_pages import PUBLISHED, SITE
key = (pathlib.Path(__file__).parent / "indexnow.key").read_text().strip()
payload = {"host": SITE.split("//")[1], "key": key, "keyLocation": f"{SITE}/{key}.txt", "urlList": [p.url for p in PUBLISHED] + [SITE + "/"]}
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json; charset=utf-8"})
print(urllib.request.urlopen(req).status)
