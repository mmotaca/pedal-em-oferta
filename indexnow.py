"""Avisa Bing/Yandex (IndexNow) sobre todas as páginas do sitemap. Roda no GitHub Actions."""
import re
import requests
from gerar_vale import SITE, INDEXNOW_KEY, OUT, main

main()
urls = re.findall(r"<loc>(.*?)</loc>", (OUT / "sitemap.xml").read_text(encoding="utf-8")) + [SITE + "/llms.txt"]
r = requests.post("https://api.indexnow.org/indexnow", json={"host": SITE.split("//")[1], "key": INDEXNOW_KEY,
                  "keyLocation": f"{SITE}/{INDEXNOW_KEY}.txt", "urlList": urls}, timeout=30)
print(f"IndexNow: {len(urls)} URLs, resposta {r.status_code} {r.text[:200]}")
r.raise_for_status()
