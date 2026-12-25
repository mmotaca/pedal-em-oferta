"""Posta no Instagram (Reels + feed) o vídeo de reels/pedido.json (tema escolhido pelo Marcelo).

Vídeo: reels/saida/<data>.mp4. Registro em reels/historico.json (categoria de cada dia, para alternar).
Antes de postar, confere no Mercado Livre o preço de cada oferta do vídeo.
Se algum preço mudou, o anúncio sumiu ou a página não carregou, NÃO posta.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import instagram as ig  # noqa: E402
import verificar  # noqa: E402
from postar import brl, desconto  # noqa: E402

PEDIDO = RAIZ / "reels" / "pedido.json"
HIST = RAIZ / "reels" / "historico.json"


def conferir_teto(ps, tetos, viagens):
    """Vídeo sem preço exato ("menos de R$ 70"): vale se o preço de agora não passa do teto. A legenda sai com o preço de agora."""
    problemas = []
    for p in ps:
        if p.get("loja") == "Shopee":
            import shopee
            res = shopee.conferir(p)
            agora = None if res.startswith(("não conferido", "SAIU")) else float(p["preco"])
        else:
            c = verificar.checar(p["link"])
            res = "página não carregou" if c is None else "anúncio indisponível"
            agora = float(c["preco"]) if c and c["ativo"] else None
            if agora is not None:
                p["preco"], p["antigo"] = agora, c["antigo"] or p.get("antigo")
            time.sleep(2)
        if agora is None:
            problemas.append(f"{p['titulo']}: {res}")
        elif agora > tetos[p["id"]]:
            problemas.append(f"{p['titulo']}: vídeo diz até {brl(tetos[p['id']])}, agora {brl(agora)}")
        else:
            print("Dentro do teto:", p["titulo"], brl(agora))
    ontem = (datetime.now(timezone(timedelta(hours=-3))) - timedelta(days=1)).strftime("%Y-%m-%d")
    for v in viagens:
        if not v["ativo"] or v["conferido"] < ontem:
            problemas.append(f"{v['destino']}: pacote sem conferência recente ({v['conferido']})")
        elif float(v["preco"]) > tetos[v["destino"]]:
            problemas.append(f"{v['destino']}: vídeo diz até {brl(tetos[v['destino']])}, agora {brl(v['preco'])}")
    return problemas


def conferir(ps):
    problemas = []
    for p in ps:
        if p.get("loja") == "Shopee":  # a página da Shopee não abre no servidor: confere pela API de afiliados
            import shopee
            novo = dict(p)
            res = shopee.conferir(novo)
            if res.startswith(("não conferido", "SAIU")):
                problemas.append(f"{p['titulo']}: {res}")
            elif abs(float(novo["preco"]) - float(p["preco"])) > 0.009:
                problemas.append(f"{p['titulo']}: no vídeo {brl(p['preco'])}, agora {brl(novo['preco'])}")
            else:
                print("Preço confere:", p["titulo"], brl(novo["preco"]))
            continue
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


def legenda(titulo, ps, tags, pedido={}):
    linhas = [titulo, ""]
    if pedido.get("texto"):
        linhas += [pedido["texto"], ""]
    for p in ps:
        d = desconto(p)
        linhas.append(f"• {p['titulo']}: {brl(p['preco'])}" + (f" ({d}% off)" if d else ""))
    for v in pedido.get("_viagens", []):
        linhas.append(f"• {v['destino']}: {brl(v['preco'])} por pessoa, mais taxas")
    linhas += ["", "👉 Link na bio: https://valeocupom.com.br", "",
               f"Preços conferidos em {verificar.hoje()}. Podem mudar a qualquer momento. Somos afiliados: podemos receber comissão da loja, sem custo extra para você.",
               "", tags]
    return "\n".join(linhas)


def main():
    pedido = json.loads(PEDIDO.read_text(encoding="utf-8"))
    hist = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else []
    if any(h["data"] == pedido["data"] for h in hist):
        print("O vídeo deste dia já foi postado.")
        return
    if not pedido.get("postar", True):
        print("Pedido marcado para não postar.")
        return
    video = f"reels/saida/{pedido['data']}.mp4"
    db = {p["id"]: p for p in json.loads((RAIZ / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
    ps = [db[i] for i in pedido["ids"]]
    if pedido.get("viagens"):
        pac = {v["destino"]: v for v in json.loads((RAIZ / "viagens.json").read_text(encoding="utf-8"))["pacotes"]}
        pedido["_viagens"] = [pac[d] for d in pedido["viagens"]]
    problemas = conferir_teto(ps, pedido["tetos"], pedido.get("_viagens", [])) if pedido.get("tetos") else conferir(ps)
    if problemas:
        print("NÃO POSTADO. Conferência de preço falhou:")
        print("\n".join("- " + x for x in problemas))
        sys.exit(1)
    ig.escolher_api()
    conta = ig.conta_ig()
    sha = os.environ["VIDEO_SHA"]
    url = f"https://raw.githubusercontent.com/{ig.REPO}/{sha}/{video}"
    import requests
    for _ in range(10):
        if requests.head(url, timeout=20).status_code == 200:
            break
        time.sleep(6)
    print("Vídeo:", url)
    cont = ig.api("POST", f"{conta}/media", media_type="REELS", video_url=url,
                  caption=legenda(pedido["legenda"], ps, pedido.get("tags", "#ofertas #achadinhos #mercadolivre"), pedido), share_to_feed="true")["id"]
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
    hist.append({"data": pedido["data"], "categoria": pedido["categoria"], "ids": pedido["ids"], "link": link})
    HIST.write_text(json.dumps(hist, indent=1, ensure_ascii=False), encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(f"Reels postado: {link}", encoding="utf-8")


if __name__ == "__main__":
    main()
