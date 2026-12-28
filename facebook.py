"""Robô das páginas do Facebook do Vale o Cupom: posta 1 oferta por execução em cada página, pela API oficial da Meta.

Roda no GitHub Actions (.github/workflows/facebook.yml).
- Cada página só posta as categorias dela (facebook.json). Página nova: acrescente um bloco com chave, nome e cats.
- Confere o preço no Mercado Livre na hora. Se subiu ou não deu para conferir, pula para a próxima oferta.
- Com "calendario" no facebook.json, --dica posta o próximo post do calendário (dica ou pergunta) e as ofertas da
  semana puxam para o tema dela. Acabou o calendário, o horário da dica vira oferta.
- Cada post sai como vídeo curto: a arte parada com trilha própria (reels/musica.py). Se o vídeo falhar, sai só a foto.
- "a_cada_dias" no facebook.json: 2 = posta dia sim, dia não, contando do primeiro post. Só vale para o horário
  automático (--agenda); disparo manual posta na hora.
- "diaria" no facebook.json: 1 oferta todo dia, inclusive nos de folga, só com itens da "origem" indicada (menos os ids em
  "fora"). Ela ocupa o horário da noite; as outras ofertas não usam esses itens.
- "fonte": "viagens" no facebook.json: as ofertas saem de viagens.json e esim.json (viagens_fb.py), não de ofertas.json.
- O link vai no texto do post: o Facebook recusa comentário do robô (pede pages_read_user_content, 24/12/2026).
Segredo: FB_TOKEN (usuário do sistema, com pages_show_list, pages_read_engagement e pages_manage_posts).
A página é achada pelo nome; se o nome mudar, atualize facebook.json (ou ponha o "id").
Uso:  python3 facebook.py            uma oferta em cada página
      python3 facebook.py --dica     a dica do dia nas páginas com calendário; oferta nas outras
      python3 facebook.py --diaria   a oferta de todo dia ("diaria" no facebook.json); oferta comum nas outras páginas
      python3 facebook.py --video    posta o vídeo pronto de facebook_videos/pedido.json (não repete)
      python3 facebook.py --previa   mostra os próximos textos, sem postar
      python3 facebook.py --vigia    diz se ontem saiu tudo e quantas dicas faltam no calendário (sai com erro se faltou)
      python3 facebook.py --teste    confere o token e as páginas, sem postar
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from postar import brl, com_preco_seguro, desconto, dia_de_post, ordenar

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
CONFIG = BASE / "facebook.json"
ESTADO = BASE / "estado_facebook.json"
PEDIDO_VIDEO = BASE / "facebook_videos" / "pedido.json"
API = "https://graph.facebook.com/v26.0"
API_VIDEO = "https://graph-video.facebook.com/v26.0"
SITE = "https://valeocupom.com.br"
REPETIR_DIAS = 15
POSTS_POR_DIA = 3  # horários no facebook.yml
SEGUNDOS = 12  # duração do vídeo
AVISAR_RESTANDO = 5  # dicas que faltam para avisar e montar o próximo bloco
TENTATIVAS = 8  # quantas ofertas conferir até achar uma com preço confirmado


def hoje():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def dia_de_folga(cfg, estado, dia):
    ini = estado.get("inicio")
    return bool(ini) and (dia - date.fromisoformat(ini)).days % cfg.get("a_cada_dias", 1) != 0


def link(p):
    return f"{SITE}/oferta/{p['slug']}/"


def legenda(p, provas=False):
    linhas = [p["titulo"], f"👉 {link(p)}", ""]
    d = desconto(p)
    linhas.append(f"De {brl(p['antigo'])} por {brl(p['preco'])} ({d}% off)" if d else f"Por {brl(p['preco'])}")
    if p.get("cupom"):
        linhas.append("🎟️ Preço com cupom: ative no anúncio antes de comprar")
    if p.get("desc"):
        linhas += ["", p["desc"]]
    if provas and p.get("pros"):
        linhas += [""] + [f"✔️ {x}" for x in p["pros"].split("\n")]
    linhas += ["", f"Preço conferido em {hoje().strftime('%d/%m')}, pode mudar a qualquer momento. "
                   "Somos afiliados: podemos receber comissão da loja, sem custo extra para você."]
    return "\n".join(linhas)


def texto_da_dica(post):
    rotulo = "Internet para a viagem" if "/esim/" in post["link"] else "Pacotes de viagem" if "/viagens/" in post["link"] else "Ofertas que a gente conferiu"
    fim = f"\n\n👉 {rotulo}: {post['link']}" if post["link"] else ""
    return f"{post['titulo']}\n\n{post['texto']}{fim}"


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


def do_link(cfg, p):
    """O item vem da lista que alimenta a oferta diária da página?"""
    return bool(cfg.get("diaria")) and p.get("origem") == cfg["diaria"]["origem"]


def fila_diaria(cfg, produtos, estado, dia):
    """Itens da oferta diária: inéditos primeiro, alternando bike infantil e adulta, do maior desconto para o menor."""
    feitos = estado.get("postados", {})
    ps = fila([p for p in produtos if do_link(cfg, p) and p["id"] not in cfg["diaria"].get("fora", [])], estado, cfg["cats"], dia)

    def infantil(p):
        return "infantil" in p["titulo"].lower()

    ja = [p for p in produtos if do_link(cfg, p) and p["id"] in feitos]
    ultimo = max(ja, key=lambda p: feitos[p["id"]], default=None)
    return sorted(ps, key=lambda p: (p["id"] in feitos, feitos.get(p["id"], ""), ultimo is not None and infantil(p) == infantil(ultimo), -desconto(p)))


def fila_comum(cfg, produtos, estado, dia):
    return fila([p for p in produtos if not do_link(cfg, p)], estado, cfg["cats"], dia, foco(cfg, estado))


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


def salvar(estados):
    ESTADO.write_text(json.dumps(estados, indent=1, ensure_ascii=False), encoding="utf-8")


def postar_dica(cfg, post, estados, pid, token):
    import arte

    publicar(pid, token, arte.dica(post["titulo"], post["itens"], cfg["nome"]), texto_da_dica(post), estados[cfg["chave"]])
    estados[cfg["chave"]]["dicas"] = estados[cfg["chave"]].get("dicas", 0) + 1
    salvar(estados)


def postar_oferta(cfg, produtos, estados, pid, token, diaria=False):
    import arte
    from verificar import checar

    estado = estados[cfg["chave"]]
    escolhida = None
    opcoes = (fila_diaria(cfg, produtos, estado, hoje())[:TENTATIVAS] if diaria else []) + fila_comum(cfg, produtos, estado, hoje())
    for p in opcoes[:TENTATIVAS * (2 if diaria else 1)]:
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
    publicar(pid, token, arte.gerar(escolhida, foto, rodape="Link no texto do post"), legenda(escolhida, provas=diaria), estado)
    estado["postados"][escolhida["id"]] = hoje().isoformat()
    estado["ultima_cat"] = escolhida["cat"]
    salvar(estados)


def postar_viagem(cfg, estados, pid, token):
    import arte
    import viagens_fb

    estado = estados[cfg["chave"]]
    for x in viagens_fb.fila(estado, hoje()):
        foto = arte.foto_produto({"img": x["foto"]["src"]})
        if foto is not None:
            break
    else:
        raise RuntimeError("Nenhum pacote ou eSIM conferido há pouco (a revisão das 19h rodou?): nada postado.")
    publicar(pid, token, arte.viagem(x, foto, cfg["nome"]), viagens_fb.legenda(x), estado)
    estado["postados"][x["id"]] = hoje().isoformat()
    estado["ofertas"] = estado.get("ofertas", 0) + 1
    salvar(estados)


def texto_do_video(ped, p):
    d = desconto(p)
    preco = f"{p['titulo']}: " + (f"de {brl(p['antigo'])} por {brl(p['preco'])} ({d}% off)" if d else brl(p["preco"]))
    return (f"{ped['gancho']}\n\n{preco}\n👉 {link(p)}\n\n{ped['fim']}\n\nPreço conferido em {hoje().strftime('%d/%m')}, pode mudar a "
            "qualquer momento. Somos afiliados: podemos receber comissão da loja, sem custo extra para você.")


def postar_video_pronto(cfg, produtos, estados, paginas):
    """Vídeo já montado (ex.: do TikTok), pedido em facebook_videos/pedido.json. Só sai se o preço dito no vídeo ainda valer."""
    from verificar import checar

    ped = json.loads(PEDIDO_VIDEO.read_text(encoding="utf-8"))
    if ped["pagina"] != cfg["chave"]:
        return
    estado = estados.setdefault(cfg["chave"], {"postados": {}})
    log = estado.setdefault("log", [])
    if any(x.get("video") == ped["video"] for x in log):
        print("Este vídeo já foi postado.")
        return
    p = next(x for x in produtos if x["id"] == ped["oferta"])
    if p["cat"] not in cfg["cats"]:
        raise RuntimeError(f"{p['titulo']} não é das categorias desta página.")
    c = checar(p["link"])
    if not c or not c["ativo"] or abs(c["preco"] - float(p["preco"])) > 0.009:
        raise RuntimeError(f"Preço do vídeo não confirmado ({brl(p['preco'])}; agora: {c}): nada postado.")
    pid, token = achar(cfg, paginas)
    post = api("POST", f"{pid}/videos", token, {"description": texto_do_video(ped, p)},
               {"source": ("post.mp4", (BASE / ped["video"]).read_bytes(), "video/mp4")}, base=API_VIDEO)["id"]
    # "video" no registro: post extra, não conta como um dos 3 do dia
    log.append({"dia": dia_de_post().isoformat(), "post": post, "musica": True, "video": ped["video"]})
    estado["postados"][p["id"]] = hoje().isoformat()
    salvar(estados)
    print("Postado:", ped["video"], f"https://www.facebook.com/{post}")


def postar_na_pagina(cfg, produtos, estados, paginas, dica=False, diaria=False):
    print("==", cfg["nome"])
    pid, token = achar(cfg, paginas)
    estado = estados.setdefault(cfg["chave"], {"postados": {}})
    posts, n = posts_do_calendario(cfg), estado.get("dicas", 0)
    if dica and n < len(posts):
        postar_dica(cfg, posts[n], estados, pid, token)
    elif cfg.get("fonte") == "viagens":
        postar_viagem(cfg, estados, pid, token)
    else:
        postar_oferta(cfg, produtos, estados, pid, token, diaria)


def esperados(cfg, estado, dia):
    """Quantos posts automáticos o dia devia ter."""
    if dia < date.fromisoformat(estado["inicio"]):
        return 0
    if not dia_de_folga(cfg, estado, dia):
        return POSTS_POR_DIA
    return int(bool(cfg.get("diaria")) and dia >= date.fromisoformat(cfg["diaria"]["desde"]))


def vigia(cfgs, estados, produtos):
    """Confere o último dia de post (até ontem) e o que resta do calendário. Usada pela tarefa diária que avisa o Marcelo."""
    ontem, ok = hoje() - timedelta(1), True
    for cfg in cfgs:
        est = estados.get(cfg["chave"], {})
        if not est.get("inicio"):
            print(cfg["nome"], "-> ainda não começou a postar")
            continue
        meta = esperados(cfg, est, ontem)
        if not meta:
            print(cfg["nome"], "-> ontem não era dia de post")
        else:
            do_dia = [x for x in est["log"] if x["dia"] == ontem.isoformat() and not x.get("video")]
            falta = len(do_dia) < meta and ontem.isoformat() != est["inicio"]  # o 1º dia pode começar no meio
            ok = ok and not falta
            print(cfg["nome"], f"-> ontem: {len(do_dia)} de {meta} posts,", sum(not x["musica"] for x in do_dia), "sem música",
                  "| FALTOU POST" if falta else "")
        if cfg.get("diaria"):
            novos = sum(p["id"] not in est.get("postados", {}) for p in fila_diaria(cfg, produtos, est, hoje()))
            print("   itens inéditos da oferta diária:", novos, "| BUSCAR MAIS ITENS" if novos <= AVISAR_RESTANDO else "")
        total = len(posts_do_calendario(cfg))
        if total:
            resta = max(total - est.get("dicas", 0), 0)
            print("   dicas restantes:", resta, "| MONTAR NOVO BLOCO" if resta <= AVISAR_RESTANDO else "")
    if not ok:
        sys.exit(1)


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    produtos = db["produtos"] if "--vigia" in sys.argv or "--video" in sys.argv else com_preco_seguro(db)
    cfgs = json.loads(CONFIG.read_text(encoding="utf-8"))["paginas"]
    estados = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    if "--previa" in sys.argv:
        for cfg in cfgs:
            print("==", cfg["nome"])
            est = estados.get(cfg["chave"], {})
            for x in posts_do_calendario(cfg)[est.get("dicas", 0):][:3]:
                print(texto_da_dica(x), end="\n" + "-" * 40 + "\n")
            if cfg.get("fonte") == "viagens":
                import viagens_fb
                for x in viagens_fb.fila(est, hoje())[:3]:
                    print(viagens_fb.legenda(x), "\n" + "-" * 40)
                continue
            for p in fila_comum(cfg, produtos, est, hoje())[:3]:
                print(legenda(p), "\n" + "-" * 40)
            if cfg.get("diaria"):
                print("[oferta diária]")
                for p in fila_diaria(cfg, produtos, est, hoje())[:3]:
                    print(legenda(p, provas=True), "\n" + "-" * 40)
        return
    if "--vigia" in sys.argv:
        return vigia(cfgs, estados, produtos)
    if not os.environ.get("FB_TOKEN", "").strip():
        if any(e.get("inicio") for e in estados.values()):
            sys.exit("FB_TOKEN sumiu: nada postado.")
        print("FB_TOKEN ainda não configurado: nada postado.")
        return
    paginas, falhas = paginas_do_token(), 0
    for cfg in cfgs:
        try:
            if "--teste" in sys.argv:
                if cfg.get("fonte") == "viagens":
                    import arte
                    import viagens_fb
                    for x in viagens_fb.fila({}, hoje()):
                        print("  foto", "ok" if arte.foto_produto({"img": x["foto"]["src"]}) else "FALHOU", x["id"])
                print("Página ok:", cfg["nome"], achar(cfg, paginas)[0])
            elif "--video" in sys.argv:
                postar_video_pronto(cfg, produtos, estados, paginas)
            elif "--diaria" in sys.argv and cfg.get("diaria") and (
                    "--agenda" not in sys.argv or dia_de_post() >= date.fromisoformat(cfg["diaria"]["desde"])):
                postar_na_pagina(cfg, produtos, estados, paginas, diaria=True)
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
