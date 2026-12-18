"""Posta no Instagram (Reels + feed) um vídeo já aprovado pelo Marcelo.

Lê reels/postar.json: {"video": "reels/saida/....mp4", "ids": [...], "titulo": "..."}.
Antes de postar, confere no Mercado Livre o preço de cada oferta do vídeo.
Se algum preço mudou, o anúncio sumiu ou a página não carregou, NÃO posta.
"""
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import instagram as ig  # noqa: E402
import verificar  # noqa: E402
from postar import brl, desconto  # noqa: E402

PEDIDO = RAIZ / "reels" / "postar.json"
FEITO = RAIZ / "reels" / "postado.json"


def conferir(ps):
    problemas = []
    for p in ps:
        c = verificar.checar(p["link"])
        if c is None:
            problemas.append(f"{p['titulo']}: página não carregou")
        elif not c["ativo"]:
            problemas.append(f"{p['titulo']}: anúncio indisponível")
        elif abs(c["preco"] - float(p["preco"])) > 0.009:
            problemas.append(f"{p['titulo']}: no vídeo {brl(p['preco'])}, agora {brl(c['preco'])}")
        else:
            print("Preço confere:", p["titulo"], brl(c["preco"]))
        time.sleep(2)
    return problemas


def legenda(titulo, ps):
    linhas = [titulo, ""]
    for p in ps:
        d = desconto(p)
        linhas.append(f"• {p['titulo']}: {brl(p['preco'])}" + (f" ({d}% off)" if d else ""))
    linhas += ["", "👉 Link na bio: https://valeocupom.com.br", "",
               f"Preços conferidos em {verificar.hoje()}. Podem mudar a qualquer momento. Somos afiliados: podemos receber comissão da loja, sem custo extra para você.",
               "", "#suplementos #creatina #whey #academia #treino #ofertas #achadinhos #mercadolivre"]
    return "\n".join(linhas)


def main():
    pedido = json.loads(PEDIDO.read_text(encoding="utf-8"))
    if FEITO.exists() and json.loads(FEITO.read_text()).get("video") == pedido["video"]:
        print("Esse vídeo já foi postado.")
        return
    db = {p["id"]: p for p in json.loads((RAIZ / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
    ps = [db[i] for i in pedido["ids"]]
    problemas = conferir(ps)
    if problemas:
        print("NÃO POSTADO. Conferência de preço falhou:")
        print("\n".join("- " + x for x in problemas))
        sys.exit(1)
    ig.escolher_api()
    conta = ig.conta_ig()
    sha = os.environ.get("GITHUB_SHA") or "HEAD"
    url = f"https://raw.githubusercontent.com/{ig.REPO}/{sha}/{pedido['video']}"
    print("Vídeo:", url)
    cont = ig.api("POST", f"{conta}/media", media_type="REELS", video_url=url,
                  caption=legenda(pedido["titulo"], ps), share_to_feed="true")["id"]
    for _ in range(40):
        st = ig.api("GET", cont, fields="status_code,status").get("status_code")
        print("status:", st)
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(ig.api("GET", cont, fields="status"))
        time.sleep(15)
    pub = ig.api("POST", f"{conta}/media_publish", creation_id=cont)
    link = ig.api("GET", pub["id"], fields="permalink").get("permalink")
    print("Reels postado:", pub["id"], link)
    FEITO.write_text(json.dumps({"video": pedido["video"], "media_id": pub["id"], "link": link,
                                 "data": date.today().isoformat()}, indent=1), encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(f"Reels postado: {link}", encoding="utf-8")


if __name__ == "__main__":
    main()
