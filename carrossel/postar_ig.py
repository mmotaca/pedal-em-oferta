"""Posta no Instagram o carrossel de carrossel/pedido.json (fotos de saida/<nome>/ig/), depois de conferir os preços.
Roda no GitHub Actions (carrossel-ig.yml). Não posta duas vezes o mesmo "nome"."""
import json, os, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "reels")]
import instagram as ig  # noqa: E402
from postar_reels import conferir_teto, legenda  # noqa: E402

HIST = RAIZ / "reels/historico.json"
pedido = json.loads((RAIZ / "carrossel/pedido.json").read_text(encoding="utf-8"))
hist = json.loads(HIST.read_text(encoding="utf-8"))
chave = pedido["nome"] + "-carrossel"
if any(h["data"] == chave for h in hist):
    sys.exit("Este carrossel já foi postado.")
db = {p["id"]: p for p in json.loads((RAIZ / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
ps = [db[i["id"]] for i in pedido["itens"]]
problemas = conferir_teto(ps, {i["id"]: i["teto"] for i in pedido["itens"]}, [])
if problemas:
    sys.exit("NÃO POSTADO. Conferência de preço falhou:\n" + "\n".join("- " + x for x in problemas))
ig.escolher_api()
conta = ig.conta_ig()
base = f"https://raw.githubusercontent.com/{ig.REPO}/{os.environ['GITHUB_SHA']}/carrossel/saida/{pedido['nome']}/ig"
filhos = []
for n in range(1, len(ps) + 3):
    c = ig.api("POST", f"{conta}/media", image_url=f"{base}/foto-{n}.jpg", is_carousel_item="true")["id"]
    ig.esperar(c)
    filhos.append(c)
i = pedido["instagram"]
cont = ig.api("POST", f"{conta}/media", media_type="CAROUSEL", children=",".join(filhos), caption=legenda(i["legenda"], ps, i["tags"], i))["id"]
ig.esperar(cont)
pub = ig.api("POST", f"{conta}/media_publish", creation_id=cont)
time.sleep(3)
link = ig.api("GET", pub["id"], fields="permalink").get("permalink")
print("Carrossel postado:", pub["id"], link)
hist.append({"data": chave, "categoria": i["categoria"], "ids": [p["id"] for p in ps], "link": link})
HIST.write_text(json.dumps(hist, indent=1, ensure_ascii=False), encoding="utf-8")
