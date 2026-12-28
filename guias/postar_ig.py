"""Posta no Instagram o carrossel de um guia: python3 guias/postar_ig.py <guia> (nome do JSON, sem extensão).
Roda no GitHub Actions (guia-instagram.yml). Fotos em guias/instagram/<guia>/. Não posta o mesmo guia duas vezes."""
import json, os, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import instagram as ig  # noqa: E402

nome = sys.argv[1]
HIST = RAIZ / "guias/instagram/postados.json"
hist = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else {}
if nome in hist:
    sys.exit(f"Este guia já foi postado: {hist[nome]}")
legenda = json.loads((RAIZ / f"guias/{nome}.json").read_text(encoding="utf-8"))["carrossel"]["legenda"]
fotos = sorted((RAIZ / f"guias/instagram/{nome}").glob("foto-*.jpg"))
if not 2 <= len(fotos) <= 10:
    sys.exit(f"O carrossel precisa de 2 a 10 fotos; achei {len(fotos)}.")
ig.escolher_api()
conta = ig.conta_ig()
base = f"https://raw.githubusercontent.com/{ig.REPO}/{os.environ['GITHUB_SHA']}/guias/instagram/{nome}"
filhos = []
for f in fotos:
    c = ig.api("POST", f"{conta}/media", image_url=f"{base}/{f.name}", is_carousel_item="true")["id"]
    ig.esperar(c)
    filhos.append(c)
cont = ig.api("POST", f"{conta}/media", media_type="CAROUSEL", children=",".join(filhos), caption=legenda)["id"]
ig.esperar(cont)
pub = ig.api("POST", f"{conta}/media_publish", creation_id=cont)["id"]
hist[nome] = pub
HIST.write_text(json.dumps(hist, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
time.sleep(3)
link = ig.api("GET", pub, fields="permalink").get("permalink")
print("Carrossel postado:", pub, link)
if link:
    hist[nome] = link
    HIST.write_text(json.dumps(hist, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
