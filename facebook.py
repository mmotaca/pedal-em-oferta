"""Robô das páginas do Facebook do Vale o Cupom: posta 1 oferta por execução em cada página, pela API oficial da Meta.

Roda no GitHub Actions (.github/workflows/facebook.yml).
- Cada página só posta as categorias dela (facebook.json). Página nova: acrescente um bloco com chave, nome e cats.
- Confere o preço no Mercado Livre na hora. Se subiu ou não deu para conferir, pula para a próxima oferta.
- Com "calendario" no facebook.json, --dica posta o próximo post do calendário (dica ou pergunta) e as ofertas da
  semana puxam para o tema dela. Acabou o calendário, o horário da dica vira oferta.
- O link vai no primeiro comentário: a Meta testa um limite de posts com link em páginas, e comentário fica fora dele.
Segredo: FB_TOKEN (usuário do sistema, com pages_show_list, pages_read_engagement, pages_manage_posts e
pages_manage_engagement). A página é achada pelo nome; se o nome mudar, atualize facebook.json (ou ponha o "id").
Uso:  python3 facebook.py            uma oferta em cada página
      python3 facebook.py --dica     a dica do dia nas páginas com calendário; oferta nas outras
      python3 facebook.py --previa   mostra os próximos textos, sem postar
      python3 facebook.py --teste    confere o token e as páginas, sem postar
"""
import importlib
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


def ergometrica(p):  # pedido do Marcelo (23/12): ergométrica não é destaque
    t = p["titulo"].lower()
    return "ergom" in t or "spinning" in t


def posts_do_calendario(cfg):
    return importlib.import_module(cfg["calendario"]).POSTS if cfg.get("calendario") else []


def foco(cfg, estado):
    """Categorias do tema da semana: as do último post do calendário que saiu."""
    posts = posts_do_calendario(cfg)
    n = estado.get("dicas", 0)
    return posts[max(n - 1, 0)]["cats"] if posts and n < len(posts) else []


def fila(produtos, estado, cats, dia, foco=()):
    """Ofertas das categorias da página que podem sair agora, na ordem de preferência."""
    feitos = estado.get("postados", {})

    def dias(p):
        return (dia - date.fromisoformat(feitos[p["id"]])).days if p["id"] in feitos else None

    ps = [p for p in ordenar(produtos)
          if p.get("cat") in cats and p.get("ativo", True) and p.get("link") and p.get("img") and p.get("slug")
          and p.get("preco") and p.get("loja") != "Amazon" and not ergometrica(p)
          and (dias(p) is None or dias(p) >= REPETIR_DIAS)]
    # inéditas primeiro, puxando para o tema da semana, sem repetir a categoria do último post; depois as postadas há mais tempo
    return sorted(ps, key=lambda p: (p["id"] in feitos, p["cat"] not in foco, p["cat"] == estado.get("ultima_cat"), -(dias(p) or 0)))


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


def paginas_do_token():
    return api("GET", "me/accounts?fields=id,name,access_token&limit=100", os.environ["FB_TOKEN"].strip()).get("data", [])


def achar(cfg, paginas):
    """(id, token) da página configurada, pelo id ou pelo nome."""
    alvo = [p for p in paginas if (p["id"] == cfg["id"] if cfg.get("id") else p["name"].strip().lower() == cfg["nome"].lower())]
    if len(alvo) != 1:
        nomes = ", ".join(f"{p['name']} ({p['id']})" for p in paginas) or "nenhuma"
        raise RuntimeError(f"Página \"{cfg['nome']}\" não encontrada. O token enxerga: {nomes}")
    return alvo[0]["id"], alvo[0]["access_token"]


def publicar(pid, token, jpg, texto):
    r = api("POST", f"{pid}/photos", token, {"caption": texto}, {"source": ("post.jpg", jpg, "image/jpeg")})
    post = r.get("post_id") or r["id"]
    print("Postado:", texto.splitlines()[0], f"https://www.facebook.com/{post}")
    return post


def salvar(estados):
    ESTADO.write_text(json.dumps(estados, indent=1, ensure_ascii=False), encoding="utf-8")


def postar_dica(cfg, post, estados, pid, token):
    import arte

    id_post = publicar(pid, token, arte.dica(post["titulo"], post["itens"], cfg["nome"]), f"{post['titulo']}\n\n{post['texto']}")
    estados[cfg["chave"]]["dicas"] = estados[cfg["chave"]].get("dicas", 0) + 1
    salvar(estados)
    if post["link"]:
        api("POST", f"{id_post}/comments", token, {"message": f"👉 Ofertas que a gente conferiu: {post['link']}"})


def postar_oferta(cfg, produtos, estados, pid, token):
    import arte
    from verificar import checar

    estado = estados[cfg["chave"]]
    escolhida = None
    for p in fila(produtos, estado, cfg["cats"], hoje(), foco(cfg, estado))[:TENTATIVAS]:
        escolhida = preco_confirmado(p, checar(p["link"]))
        print("Conferindo:", p["titulo"], "->", "ok" if escolhida else "preço não confirmado, pulando")
        if escolhida:
            break
    if not escolhida:
        print("Nenhuma oferta com preço confirmado agora.")
        return
    foto = arte.foto_produto(escolhida)
    if foto is None:
        raise RuntimeError("A foto do produto não baixou: nada postado.")
    id_post = publicar(pid, token, arte.gerar(escolhida, foto, rodape="Link no comentário"), legenda(escolhida))
    estado["postados"][escolhida["id"]] = hoje().isoformat()
    estado["ultima_cat"] = escolhida["cat"]
    salvar(estados)
    api("POST", f"{id_post}/comments", token, {"message": comentario(escolhida)})


def postar_na_pagina(cfg, produtos, estados, paginas, dica=False):
    print("==", cfg["nome"])
    pid, token = achar(cfg, paginas)
    estado = estados.setdefault(cfg["chave"], {"postados": {}})
    posts, n = posts_do_calendario(cfg), estado.get("dicas", 0)
    if dica and n < len(posts):
        postar_dica(cfg, posts[n], estados, pid, token)
    else:
        postar_oferta(cfg, produtos, estados, pid, token)


def main():
    produtos = json.loads(OFERTAS.read_text(encoding="utf-8"))["produtos"]
    cfgs = json.loads(CONFIG.read_text(encoding="utf-8"))["paginas"]
    estados = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    if "--previa" in sys.argv:
        for cfg in cfgs:
            print("==", cfg["nome"])
            est = estados.get(cfg["chave"], {})
            for x in posts_do_calendario(cfg)[est.get("dicas", 0):][:3]:
                print(x["titulo"], x["texto"], sep="\n\n", end="\n" + "-" * 40 + "\n")
            for p in fila(produtos, est, cfg["cats"], hoje(), foco(cfg, est))[:3]:
                print(legenda(p), "\n[comentário]", comentario(p), "\n" + "-" * 40)
        return
    if not os.environ.get("FB_TOKEN", "").strip():
        print("FB_TOKEN ainda não configurado: nada postado.")
        return
    paginas, falhas = paginas_do_token(), 0
    for cfg in cfgs:
        try:
            if "--teste" in sys.argv:
                print("Página ok:", cfg["nome"], achar(cfg, paginas)[0])
            else:
                postar_na_pagina(cfg, produtos, estados, paginas, "--dica" in sys.argv)
        except Exception as e:  # uma página com problema não impede as outras
            falhas += 1
            print("FALHOU:", cfg["nome"], "->", e)
    if falhas:
        sys.exit(1)


if __name__ == "__main__":
    main()
