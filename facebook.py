"""Robô da página do Facebook "Vale o Cupom": posta 1 oferta por execução (foto + texto), pela API oficial da Meta.

Roda no GitHub Actions (.github/workflows/facebook.yml).
- 2 de cada 3 posts saem do tema da semana (facebook.json); o outro sai dos demais nichos.
- Confere o preço no Mercado Livre na hora. Se subiu ou não deu para conferir, pula para a próxima oferta.
- O link vai no primeiro comentário: a Meta testa um limite de posts com link em páginas, e comentário fica fora dele.
Segredo: FB_TOKEN (usuário do sistema, com pages_show_list, pages_read_engagement, pages_manage_posts e
pages_manage_engagement). Opcional: variável FB_PAGE_ID, se o token enxergar mais de uma página.
Uso:  python3 facebook.py --previa   mostra os próximos textos, sem postar
      python3 facebook.py --teste    confere o token e a página, sem postar
"""
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from postar import brl, desconto, ordenar

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
CONFIG = BASE / "facebook.json"
ESTADO = BASE / "estado_facebook.json"
API = "https://graph.facebook.com/v26.0"
SITE = "https://valeocupom.com.br"
REPETIR_DIAS = 15
TENTATIVAS = 8  # quantas ofertas conferir até achar uma com preço confirmado


def hoje():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def link(p):
    return f"{SITE}/oferta/{p['slug']}/"


def legenda(p):
    linhas = [p["titulo"], ""]
    d = desconto(p)
    linhas.append(f"De {brl(p['antigo'])} por {brl(p['preco'])} ({d}% off)" if d else f"Por {brl(p['preco'])}")
    if p.get("cupom"):
        linhas.append("🎟️ Preço com cupom: ative no anúncio antes de comprar")
    if p.get("desc"):
        linhas += ["", p["desc"]]
    linhas += ["", "👇 Link no primeiro comentário", "",
               f"Preço conferido em {hoje().strftime('%d/%m')}, pode mudar a qualquer momento. "
               "Somos afiliados: podemos receber comissão da loja, sem custo extra para você."]
    return "\n".join(linhas)


def comentario(p):
    return f"👉 Ver a oferta: {link(p)}"


def ergometrica(p):
    t = p["titulo"].lower()
    return "ergom" in t or "spinning" in t


def tema_valido(cfg, dia):
    t = cfg.get("tema") or {}
    try:
        return t if t.get("cats") and dia <= date.fromisoformat(t["ate"]) else {}
    except (KeyError, ValueError):
        return {}


def fila(produtos, estado, cfg, dia):
    """Ofertas que podem sair agora, na ordem de preferência."""
    feitos = estado.get("postados", {})

    def dias(i):
        return (dia - date.fromisoformat(feitos[i])).days

    ps = [p for p in ordenar(produtos)
          if p.get("ativo", True) and p.get("link") and p.get("img") and p.get("slug") and p.get("preco")
          and p.get("loja") != "Amazon" and (p["id"] not in feitos or dias(p["id"]) >= REPETIR_DIAS)]
    cats = tema_valido(cfg, dia).get("cats", [])
    vez_do_tema = estado.get("total", 0) % 3 != 2
    return sorted(ps, key=lambda p: (
        ergometrica(p),  # pedido do Marcelo (23/12): ergométrica não é destaque
        bool(cats) and (p.get("cat") in cats) != vez_do_tema,
        p["id"] in feitos,
        p.get("cat") == estado.get("ultima_cat"),
    ))


def preco_confirmado(p, c):
    """Devolve a oferta com o preço de agora, ou None se não dá para garantir o que o post diz.

    A página pública não mostra cupom: oferta com cupom é comparada com o último preço público conhecido."""
    if not c or not c["ativo"]:
        return None
    if p.get("cupom"):
        ref = p.get("preco_sem_cupom")
        return dict(p) if ref and c["preco"] <= float(ref) * 1.01 else None
    if c["preco"] > float(p["preco"]) * 1.01:
        return None
    q = dict(p, preco=c["preco"])
    if c["antigo"] and c["antigo"] > c["preco"]:
        q["antigo"] = c["antigo"]
    return q


def api(metodo, caminho, token, dados=None, files=None):
    import requests
    # token no cabeçalho: não aparece no endereço nem nas mensagens de erro
    r = requests.request(metodo, f"{API}/{caminho}", headers={"Authorization": f"Bearer {token}"},
                         data=dados, files=files, timeout=60)
    resp = r.json()
    if r.status_code >= 400 or "error" in resp:
        raise RuntimeError(f"Facebook recusou {caminho}: {resp.get('error', resp)}")
    return resp


def pagina():
    """(id, token da página) a partir do token do usuário do sistema."""
    paginas = api("GET", "me/accounts?fields=id,name,access_token&limit=100", os.environ["FB_TOKEN"].strip()).get("data", [])
    alvo = os.environ.get("FB_PAGE_ID", "").strip()
    achadas = [p for p in paginas if (p["id"] == alvo if alvo else True)]
    if len(achadas) != 1:
        nomes = ", ".join(f"{p['name']} ({p['id']})" for p in paginas) or "nenhuma"
        sys.exit(f"Preciso de exatamente uma página. O token enxerga: {nomes}. Se houver mais de uma, crie a variável FB_PAGE_ID.")
    print("Página:", achadas[0]["name"], achadas[0]["id"])
    return achadas[0]["id"], achadas[0]["access_token"]


def postar(p, arte_jpg):
    pid, token = pagina()
    r = api("POST", f"{pid}/photos", token, {"caption": legenda(p)}, {"source": ("oferta.jpg", arte_jpg, "image/jpeg")})
    post = r.get("post_id") or r["id"]
    print("Postado no Facebook:", p["titulo"], f"https://www.facebook.com/{post}")
    return post, token


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    cfg = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {"postados": {}, "total": 0}
    pendentes = fila(db["produtos"], estado, cfg, hoje())
    if "--previa" in sys.argv:
        for p in pendentes[:3]:
            print(legenda(p), "\n[comentário]", comentario(p), "\n" + "-" * 40)
        return
    if not os.environ.get("FB_TOKEN", "").strip():
        print("FB_TOKEN ainda não configurado: nada postado.")
        return
    if "--teste" in sys.argv:
        pagina()
        return
    import arte
    from verificar import checar

    escolhida = None
    for p in pendentes[:TENTATIVAS]:
        escolhida = preco_confirmado(p, checar(p["link"]))
        print("Conferindo:", p["titulo"], "->", "ok" if escolhida else "preço não confirmado, pulando")
        if escolhida:
            break
    if not escolhida:
        print("Nenhuma oferta com preço confirmado agora.")
        return
    foto = arte.foto_produto(escolhida)
    if foto is None:
        sys.exit("A foto do produto não baixou: nada postado.")
    post, token = postar(escolhida, arte.gerar(escolhida, foto, rodape="Link no comentário"))
    estado["postados"][escolhida["id"]] = hoje().isoformat()
    estado["total"] = estado.get("total", 0) + 1
    estado["ultima_cat"] = escolhida.get("cat", "")
    ESTADO.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")
    api("POST", f"{post}/comments", token, {"message": comentario(escolhida)})  # se falhar, o workflow avisa por e-mail
    print("Link comentado.")


if __name__ == "__main__":
    main()
