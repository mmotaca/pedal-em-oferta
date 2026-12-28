"""Robô do Instagram do Vale o Cupom: posta 1 oferta por execução, pela API oficial da Meta
(Instagram API com login do Instagram, conta profissional).

Roda no GitHub Actions (.github/workflows/instagram.yml).
Segredos: IG_TOKEN (token de acesso de longa duração). Opcional: GH_PAT para salvar o token renovado.
A arte é gerada por arte.py, salva em ig/<id>.jpg, enviada ao GitHub e lida pela Meta pelo link público.
Uso local para ver as legendas sem postar:  python3 instagram.py --previa
"""
import json
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import arte
from postar import brl, com_preco_seguro, desconto, dia_de_post, ordenar

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
ESTADO = BASE / "estado.json"
# Dois tipos de token: do login do Instagram (graph.instagram.com) ou do Facebook / usuário do sistema
# (graph.facebook.com, com IG_USER_ID). O robô testa o primeiro e, se não servir, usa o segundo.
IG_HOST = "https://graph.instagram.com"
FB_HOST = "https://graph.facebook.com/v21.0"
API = IG_HOST
FB = False
REPO = os.environ.get("GITHUB_REPOSITORY", "mmotaca/pedal-em-oferta")
TAGS = {
    "Esporte e ciclismo": "#ciclismo #bike #pedal #mtb #ofertas #cupomdedesconto #promoção",
    "Calçados e roupas": "#tenis #moda #lookdodia #ofertas #cupomdedesconto #promoção #achadinhos",
    "Beleza": "#beleza #skincare #maquiagem #cabelo #ofertas #cupomdedesconto #achadinhos",
    "Casa": "#casa #eletrodomesticos #verao #ofertas #cupomdedesconto #achadinhos",
    "Bebês e brinquedos": "#brinquedos #lego #presente #natal #ofertas #cupomdedesconto #achadinhos",
}
AULAS = "#voltaasaulas #materialescolar #mochila #escola #ofertas #cupomdedesconto #achadinhos"
AULAS_CATS = ("Bolsas e mochilas", "Lancheiras e garrafas", "Material escolar", "Mesa de estudo")
REPETIR_DIAS = 15  # oferta já postada volta à fila depois disso, se ainda tiver cupom


def legenda(p):
    linhas = [p["titulo"], ""]
    d = desconto(p)
    if d:
        linhas.append(f"De {brl(p['antigo'])} por {brl(p['preco'])} ({d}% off)")
    else:
        linhas.append(f"Por {brl(p['preco'])}")
    if p.get("cupom"):
        linhas.append("🎟️ Tem cupom: ative no anúncio antes de comprar")
    if p.get("desc"):
        linhas += ["", p["desc"]]
    linhas += ["", "👉 Link na bio: https://valeocupom.com.br", "",
               "Preço e cupom podem mudar a qualquer momento. Somos afiliados: podemos receber comissão da loja, sem custo extra para você.",
               "", AULAS if p.get("aulas") or (p.get("cat") in AULAS_CATS and date.today().month in (12, 1, 2))
               else TAGS.get(p.get("nicho", ""), "#ofertas #cupomdedesconto #promoção")]
    return "\n".join(linhas)


def api(metodo, caminho, **params):
    import requests
    params["access_token"] = os.environ["IG_TOKEN"].strip()
    r = requests.request(metodo, f"{API}/{caminho}", params=params, timeout=60)
    dados = r.json()
    if r.status_code >= 400 or "error" in dados:
        raise RuntimeError(f"Instagram recusou {caminho}: {dados}")
    return dados


def escolher_api():
    global API, FB
    try:
        api("GET", "me", fields="user_id,username")
        API, FB = IG_HOST, False
    except Exception as e:
        if not os.environ.get("IG_USER_ID", "").strip():
            raise
        print("Token não é do login do Instagram, usando graph.facebook.com:", str(e)[:120])
        API, FB = FB_HOST, True


def renovar_token():
    if FB:
        return
    """O token dura 60 dias; renovar com frequência mantém ele válido. Se vier um token novo, grava para o workflow salvar."""
    try:
        novo = api("GET", "refresh_access_token", grant_type="ig_refresh_token").get("access_token")
        if novo and novo != os.environ["IG_TOKEN"].strip():
            (BASE / ".ig_token_novo").write_text(novo)
            print("Token renovado (novo valor).")
        else:
            print("Token renovado.")
    except Exception as e:
        print("Renovação do token não feita agora:", e)


def miniatura(dados, destino):
    """Versão pequena da arte para a vitrine do Instagram no site."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(dados)).convert("RGB")
    im.thumbnail((360, 450))
    im.save(destino, "JPEG", quality=78, optimize=True, progressive=True)


def registrar_feed(nome):
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    estado["ig_feed"] = (estado.get("ig_feed", []) + [nome])[-12:]
    ESTADO.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")


def publicar_artes(arquivos):
    """arquivos: lista de (nome, bytes). Salva em ig/, envia ao GitHub num push só e devolve os links públicos."""
    (BASE / "ig").mkdir(exist_ok=True)
    git = lambda *a: subprocess.run(["git", *a], cwd=BASE, check=True, capture_output=True, text=True).stdout.strip()
    (BASE / "ig" / "thumb").mkdir(exist_ok=True)
    for nome, dados in arquivos:
        (BASE / "ig" / nome).write_bytes(dados)
        miniatura(dados, BASE / "ig" / "thumb" / nome)
        git("add", str(BASE / "ig" / nome), str(BASE / "ig" / "thumb" / nome))
    if git("diff", "--cached", "--name-only"):  # numa nova tentativa a arte pode já estar salva
        git("commit", "-m", f"Arte do Instagram {arquivos[0][0].split('.')[0]} [skip ci]")
    for _ in range(3):
        try:
            git("pull", "--rebase")
            git("push")
            break
        except subprocess.CalledProcessError:
            time.sleep(5)
    sha = git("rev-parse", "HEAD")
    urls = [f"https://raw.githubusercontent.com/{REPO}/{sha}/ig/{nome}" for nome, _ in arquivos]
    import requests
    for _ in range(10):  # espera os arquivos ficarem públicos
        if all(requests.head(u, timeout=20).status_code == 200 for u in urls):
            break
        time.sleep(6)
    return urls


def publicar_arte(p):
    return publicar_artes([(f"{p['id']}.jpg", arte.gerar(p))])[0]


def conta_ig():
    if FB:
        conta = os.environ["IG_USER_ID"].strip()
        uid = api("GET", conta, fields="username")
    else:
        uid = api("GET", "me", fields="user_id,username")
        conta = uid.get("user_id") or uid.get("id")
    print("Conta:", uid.get("username"))
    return conta


def esperar(cont):
    for _ in range(10):
        st = api("GET", cont, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram não processou a arte: {st}")
        time.sleep(20)


def legenda_top(ps):
    linhas = ["Top 5 ofertas da semana 🏷️", ""]
    for i, p in enumerate(ps, 1):
        d = desconto(p)
        linhas.append(f"{i}. {p['titulo']}: {brl(p['preco'])}" + (f" ({d}% off)" if d else "") + (" com cupom" if p.get("cupom") else ""))
    linhas += ["", "👉 Link na bio: https://valeocupom.com.br", "",
               "Preço e cupom podem mudar a qualquer momento. Somos afiliados: podemos receber comissão da loja, sem custo extra para você.",
               "", "#ofertas #cupomdedesconto #promoção #achadinhos #top5"]
    return "\n".join(linhas)


def top5(produtos):
    """Melhores da semana: cupom primeiro, depois maior desconto, no máximo 2 por nicho."""
    ps, por_nicho = [], {}
    for p in sorted(produtos, key=lambda p: (not p.get("cupom"), -desconto(p))):
        if por_nicho.get(p.get("nicho"), 0) < 2:
            ps.append(p)
            por_nicho[p.get("nicho")] = por_nicho.get(p.get("nicho"), 0) + 1
        if len(ps) == 5:
            break
    resto = [p for p in sorted(produtos, key=lambda p: (not p.get("cupom"), -desconto(p))) if p not in ps]
    return sorted((ps + resto)[:5], key=lambda p: (not p.get("cupom"), -desconto(p)))


def postar_carrossel(ps):
    conta = conta_ig()
    hoje = dia_de_post()
    arquivos = [(f"top5-{hoje.isoformat()}.jpg", arte.capa(ps, f"Conferidas em {hoje.strftime('%d/%m/%Y')}"))]
    arquivos += [(f"{p['id']}.jpg", arte.gerar(p)) for p in ps]
    urls = publicar_artes(arquivos)
    filhos = []
    for u in urls:
        c = api("POST", f"{conta}/media", image_url=u, is_carousel_item="true")["id"]
        esperar(c)
        filhos.append(c)
    cont = api("POST", f"{conta}/media", media_type="CAROUSEL", children=",".join(filhos), caption=legenda_top(ps))["id"]
    esperar(cont)
    pub = api("POST", f"{conta}/media_publish", creation_id=cont)
    print("Carrossel Top 5 postado no Instagram:", pub.get("id"))
    registrar_feed(arquivos[0][0])


def postar(p):
    conta = conta_ig()
    url = publicar_arte(p)
    print("Arte:", url)
    cont = api("POST", f"{conta}/media", image_url=url, caption=legenda(p))["id"]
    esperar(cont)
    pub = api("POST", f"{conta}/media_publish", creation_id=cont)
    print("Postado no Instagram:", p["titulo"], pub.get("id"))


def falta_top5():
    """Domingo sem o carrossel Top 5 ainda: vale para o primeiro post do dia, em qualquer horário (o GitHub atrasa)."""
    dia = dia_de_post()
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    return dia.weekday() == 6 and f"top5-{dia.isoformat()}.jpg" not in estado.get("ig_feed", [])


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    produtos = ordenar([p for p in com_preco_seguro(db) if p.get("link") and p.get("ativo", True) and p.get("img")])
    if "--previa" in sys.argv:
        for p in produtos[:3]:
            print(legenda(p), "\n", "-" * 40)
        return
    if not os.environ.get("IG_TOKEN", "").strip():
        print("IG_TOKEN ainda não configurado: nada postado.")
        return
    escolher_api()
    if "--teste" in sys.argv:  # só leitura: confere token, conta e cota de publicação
        conta = conta_ig()
        print("Cota:", api("GET", f"{conta}/content_publishing_limit", fields="quota_usage,config").get("data"))
        print("Instagram ok: nada postado.")
        return
    renovar_token()
    from datetime import date
    hoje = date.today()
    if "--carrossel" in sys.argv or (falta_top5() and "--um" not in sys.argv):
        ps = top5(produtos)
        if len(ps) >= 3:
            postar_carrossel(ps)
            return
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    feitos = estado.get("ig_postados", {})
    if isinstance(feitos, list):  # formato antigo: lista de ids
        feitos = {i: hoje.isoformat() for i in feitos}
    def dias(i):
        try:
            return (hoje - date.fromisoformat(feitos[i])).days
        except Exception:
            return 0
    ineditas = [p for p in produtos if p["id"] not in feitos]
    repetir = sorted([p for p in produtos if p["id"] in feitos and p.get("cupom") and dias(p["id"]) >= REPETIR_DIAS], key=lambda p: -dias(p["id"]))
    pendentes = ineditas or repetir
    if not pendentes:
        print("Nenhuma oferta nova nem para repetir hoje.")
        return
    ultimos = estado.get("ig_ultimos_nichos", [estado.get("ig_ultimo_nicho", "")])
    pendentes = sorted(pendentes, key=lambda p: len(ultimos) - ultimos.index(p.get("nicho")) if p.get("nicho") in ultimos else 0)
    p = pendentes[0]
    postar(p)
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}  # relê: o push acima pode ter trazido mudanças
    feitos[p["id"]] = hoje.isoformat()
    estado["ig_postados"] = feitos
    estado["ig_ultimo_nicho"] = p.get("nicho", "")
    estado["ig_ultimos_nichos"] = ([p.get("nicho", "")] + [n for n in ultimos if n != p.get("nicho")])[:2]
    estado["ig_feed"] = (estado.get("ig_feed", []) + [f"{p['id']}.jpg"])[-12:]
    ESTADO.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    main()
