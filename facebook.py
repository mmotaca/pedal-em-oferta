"""Robô das páginas do Facebook do Vale o Cupom: posta 1 oferta por execução em cada página, pela API oficial da Meta.

Roda no GitHub Actions (.github/workflows/facebook.yml).
- Cada página só posta as categorias dela (facebook.json). Página nova: acrescente um bloco com chave, nome e cats.
- Confere o preço no Mercado Livre na hora. Se subiu ou não deu para conferir, pula para a próxima oferta.
- Com "calendario" no facebook.json, --dica posta o próximo post do calendário (dica ou pergunta) e as ofertas da
  semana puxam para o tema dela. Acabou o calendário, o horário da dica vira oferta.
- Cada post sai como vídeo curto: a arte parada com trilha própria (reels/musica.py). Se o vídeo falhar, sai só a foto.
- "a_cada_dias" no facebook.json: 2 = posta dia sim, dia não, contando do primeiro post. Só vale para o horário
  automático (--agenda); disparo manual posta na hora.
- O link vai no primeiro comentário: a Meta testa um limite de posts com link em páginas, e comentário fica fora dele.
  Se o comentário for recusado, o link entra no texto do post.
Segredo: FB_TOKEN (usuário do sistema, com pages_show_list, pages_read_engagement, pages_manage_posts e
pages_manage_engagement). A página é achada pelo nome; se o nome mudar, atualize facebook.json (ou ponha o "id").
Uso:  python3 facebook.py            uma oferta em cada página
      python3 facebook.py --dica     a dica do dia nas páginas com calendário; oferta nas outras
      python3 facebook.py --previa   mostra os próximos textos, sem postar
      python3 facebook.py --vigia    diz se ontem saiu tudo e quantas dicas faltam no calendário (sai com erro se faltou)
      python3 facebook.py --links    põe o link nos posts que ficaram sem ele
      python3 facebook.py --teste    confere o token e as páginas, sem postar
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from postar import brl, desconto, ordenar

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
CONFIG = BASE / "facebook.json"
ESTADO = BASE / "estado_facebook.json"
API = "https://graph.facebook.com/v26.0"
API_VIDEO = "https://graph-video.facebook.com/v26.0"
SITE = "https://valeocupom.com.br"
REPETIR_DIAS = 15
POSTS_POR_DIA = 3  # horários no facebook.yml
AVISO_LINK = "👇 Link no primeiro comentário"
SEGUNDOS = 12  # duração do vídeo
AVISAR_RESTANDO = 5  # dicas que faltam para avisar e montar o próximo bloco
TENTATIVAS = 8  # quantas ofertas conferir até achar uma com preço confirmado


def hoje():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def dia_de_post():
    """O dia do horário programado: o GitHub atrasa horas, e o post das 20h pode rodar depois da meia-noite."""
    return (datetime.now(ZoneInfo("America/Sao_Paulo")) - timedelta(hours=5)).date()


def dia_de_folga(cfg, estado, dia):
    ini = estado.get("inicio")
    return bool(ini) and (dia - date.fromisoformat(ini)).days % cfg.get("a_cada_dias", 1) != 0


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
    linhas += ["", AVISO_LINK, "",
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


def api(metodo, caminho, token, dados=None, files=None, base=API):
    import requests
    # token no cabeçalho: não aparece no endereço nem nas mensagens de erro
    r = requests.request(metodo, f"{base}/{caminho}", headers={"Authorization": f"Bearer {token}"},
                         data=dados, files=files, timeout=120)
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


def video(jpg, semente):
    """MP4 da arte parada com trilha sintetizada por nós (sem direitos de terceiros). A semente muda a trilha."""
    with tempfile.TemporaryDirectory() as d:
        foto, som, mp4 = (os.path.join(d, x) for x in ("a.jpg", "a.wav", "a.mp4"))
        Path(foto).write_bytes(jpg)
        subprocess.run([sys.executable, str(BASE / "reels" / "musica.py"), som, str(SEGUNDOS), str(semente)], check=True, timeout=60)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", foto, "-i", som, "-t", str(SEGUNDOS),
                        "-vf", "format=yuv420p", "-c:v", "libx264", "-tune", "stillimage", "-crf", "20",
                        "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100",
                        "-movflags", "+faststart", mp4], check=True, timeout=120)
        return Path(mp4).read_bytes()


def publicar(pid, token, jpg, texto, estado):
    """Posta como vídeo com música; se o vídeo não montar ou o Facebook recusar, posta a foto. Anota no estado."""
    log = estado.setdefault("log", [])
    try:
        mp4 = video(jpg, sum(map(ord, texto)))
        # erro de rede aqui não cai na foto: o vídeo pode ter entrado, e o post sairia duas vezes
        post, musica = api("POST", f"{pid}/videos", token, {"description": texto}, {"source": ("post.mp4", mp4, "video/mp4")},
                           base=API_VIDEO)["id"], True
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        if type(e).__module__.startswith("requests"):
            raise
        print("::warning::Sem música neste post, vai só a foto:", e)
        r = api("POST", f"{pid}/photos", token, {"caption": texto}, {"source": ("post.jpg", jpg, "image/jpeg")})
        post, musica = r.get("post_id") or r["id"], False
    estado.setdefault("inicio", dia_de_post().isoformat())
    log.append({"dia": dia_de_post().isoformat(), "post": post, "musica": musica})
    del log[:-60]
    print("Postado:", texto.splitlines()[0], f"https://www.facebook.com/{post}")
    return post


def comentar(id_post, token, texto):
    """O vídeo leva um tempo para aceitar comentário depois de enviado. Sem permissão (código 200), não adianta insistir."""
    for i in range(5):
        try:
            return api("POST", f"{id_post}/comments", token, {"message": texto})
        except RuntimeError as e:
            if i == 4 or "'code': 200" in str(e):
                raise
            time.sleep(20)


def por_link(pid, id_post, token, texto):
    """Link no comentário; se o Facebook recusar, edita o texto do post e põe o link nele. Post nunca fica sem link."""
    for alvo in [id_post] + ([] if "_" in id_post else [f"{pid}_{id_post}"]):
        try:
            comentar(alvo, token, texto)
            print("Link no comentário:", texto)
            return
        except RuntimeError as e:
            print("::warning::Comentário recusado:", e)
    campo = "message" if "_" in id_post else "description"
    atual = api("GET", f"{id_post}?fields={campo}", token).get(campo, "")
    novo = atual.replace(AVISO_LINK, texto) if AVISO_LINK in atual else f"{atual}\n\n{texto}"
    api("POST", id_post, token, {campo: novo})
    print("Link no texto do post:", texto)


def levar_link(pid, token, texto, estados, estado):
    """Anota o link como pendente antes de tentar: se falhar, a próxima execução tenta de novo."""
    reg = estado["log"][-1]
    reg["falta_link"] = texto
    salvar(estados)
    por_link(pid, reg["post"], token, texto)
    del reg["falta_link"]
    salvar(estados)


def links_pendentes(pid, token, estados, estado):
    for reg in estado.get("log", []):
        if reg.get("falta_link"):
            por_link(pid, reg["post"], token, reg["falta_link"])
            del reg["falta_link"]
            salvar(estados)


def salvar(estados):
    ESTADO.write_text(json.dumps(estados, indent=1, ensure_ascii=False), encoding="utf-8")


def postar_dica(cfg, post, estados, pid, token):
    import arte

    publicar(pid, token, arte.dica(post["titulo"], post["itens"], cfg["nome"]), f"{post['titulo']}\n\n{post['texto']}",
                       estados[cfg["chave"]])
    estados[cfg["chave"]]["dicas"] = estados[cfg["chave"]].get("dicas", 0) + 1
    salvar(estados)
    if post["link"]:
        levar_link(pid, token, f"👉 Ofertas que a gente conferiu: {post['link']}", estados, estados[cfg["chave"]])


def postar_oferta(cfg, produtos, estados, pid, token):
    import arte
    from verificar import checar

    estado = estados[cfg["chave"]]
    escolhida = None
    for p in fila(produtos, estado, cfg["cats"], hoje(), foco(cfg, estado))[:TENTATIVAS]:
        if p.get("loja") == "Shopee":  # Shopee: confere pela API de afiliados (shopee.py)
            from shopee import conferir
            conferir(p)
            escolhida = dict(p) if p.get("ativo", True) else None
        else:
            escolhida = preco_confirmado(p, checar(p["link"]))
        print("Conferindo:", p["titulo"], "->", "ok" if escolhida else "preço não confirmado, pulando")
        if escolhida:
            break
    if not escolhida:
        raise RuntimeError("Nenhuma oferta com preço confirmado agora: nada postado.")
    foto = arte.foto_produto(escolhida)
    if foto is None:
        raise RuntimeError("A foto do produto não baixou: nada postado.")
    publicar(pid, token, arte.gerar(escolhida, foto, rodape="Link no comentário"), legenda(escolhida), estado)
    estado["postados"][escolhida["id"]] = hoje().isoformat()
    estado["ultima_cat"] = escolhida["cat"]
    salvar(estados)
    levar_link(pid, token, comentario(escolhida), estados, estado)


def postar_na_pagina(cfg, produtos, estados, paginas, dica=False):
    print("==", cfg["nome"])
    pid, token = achar(cfg, paginas)
    estado = estados.setdefault(cfg["chave"], {"postados": {}})
    try:
        links_pendentes(pid, token, estados, estado)
    except RuntimeError as e:  # não impede o post de hoje; continua anotado para a próxima
        print("::warning::Link pendente ainda recusado:", e)
    posts, n = posts_do_calendario(cfg), estado.get("dicas", 0)
    if dica and n < len(posts):
        postar_dica(cfg, posts[n], estados, pid, token)
    else:
        postar_oferta(cfg, produtos, estados, pid, token)


def vigia(cfgs, estados):
    """Confere o último dia de post (até ontem) e o que resta do calendário. Usada pela tarefa diária que avisa o Marcelo."""
    ontem, ok = hoje() - timedelta(1), True
    for cfg in cfgs:
        est = estados.get(cfg["chave"], {})
        if not est.get("inicio"):
            print(cfg["nome"], "-> ainda não começou a postar")
            continue
        if dia_de_folga(cfg, est, ontem) or ontem < date.fromisoformat(est["inicio"]):
            print(cfg["nome"], "-> ontem não era dia de post")
        else:
            do_dia = [x for x in est["log"] if x["dia"] == ontem.isoformat()]
            falta = len(do_dia) < POSTS_POR_DIA and ontem.isoformat() != est["inicio"]  # o 1º dia pode começar no meio
            ok = ok and not falta
            sem_link = [x["post"] for x in est["log"] if x.get("falta_link")]
            ok = ok and not sem_link
            print(cfg["nome"], f"-> ontem: {len(do_dia)} de {POSTS_POR_DIA} posts,", sum(not x["musica"] for x in do_dia), "sem música",
                  "| FALTOU POST" if falta else "", f"| POST SEM LINK {sem_link}" if sem_link else "")
        total = len(posts_do_calendario(cfg))
        if total:
            resta = max(total - est.get("dicas", 0), 0)
            print("   dicas restantes:", resta, "| MONTAR NOVO BLOCO" if resta <= AVISAR_RESTANDO else "")
    if not ok:
        sys.exit(1)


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
    if "--vigia" in sys.argv:
        return vigia(cfgs, estados)
    if not os.environ.get("FB_TOKEN", "").strip():
        if any(e.get("inicio") for e in estados.values()):
            sys.exit("FB_TOKEN sumiu: nada postado.")
        print("FB_TOKEN ainda não configurado: nada postado.")
        return
    paginas, falhas = paginas_do_token(), 0
    for cfg in cfgs:
        try:
            if "--teste" in sys.argv:
                print("Página ok:", cfg["nome"], achar(cfg, paginas)[0])
            elif "--links" in sys.argv:
                pid, token = achar(cfg, paginas)
                links_pendentes(pid, token, estados, estados.get(cfg["chave"], {}))
            elif "--agenda" in sys.argv and dia_de_folga(cfg, estados.get(cfg["chave"], {}), dia_de_post()):
                print(cfg["nome"], "-> hoje não é dia de post")
            else:
                postar_na_pagina(cfg, produtos, estados, paginas, "--dica" in sys.argv)
        except Exception as e:  # uma página com problema não impede as outras
            falhas += 1
            print("FALHOU:", cfg["nome"], "->", e)
    if falhas:
        sys.exit(1)


if __name__ == "__main__":
    main()
