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
from pathlib import Path

import arte
from postar import brl, desconto, ordenar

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
}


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
               "", TAGS.get(p.get("nicho", ""), "#ofertas #cupomdedesconto #promoção")]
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


def publicar_arte(p):
    (BASE / "ig").mkdir(exist_ok=True)
    caminho = BASE / "ig" / f"{p['id']}.jpg"
    caminho.write_bytes(arte.gerar(p))
    git = lambda *a: subprocess.run(["git", *a], cwd=BASE, check=True, capture_output=True, text=True).stdout.strip()
    git("add", str(caminho))
    git("commit", "-m", f"Arte do Instagram {p['id']} [skip ci]")
    for _ in range(3):
        try:
            git("pull", "--rebase")
            git("push")
            break
        except subprocess.CalledProcessError:
            time.sleep(5)
    sha = git("rev-parse", "HEAD")
    url = f"https://raw.githubusercontent.com/{REPO}/{sha}/ig/{p['id']}.jpg"
    import requests
    for _ in range(10):  # espera o arquivo ficar público
        if requests.head(url, timeout=20).status_code == 200:
            return url
        time.sleep(6)
    return url


def postar(p):
    if FB:
        conta = os.environ["IG_USER_ID"].strip()
        uid = api("GET", conta, fields="username")
    else:
        uid = api("GET", "me", fields="user_id,username")
        conta = uid.get("user_id") or uid.get("id")
    print("Conta:", uid.get("username"))
    url = publicar_arte(p)
    print("Arte:", url)
    cont = api("POST", f"{conta}/media", image_url=url, caption=legenda(p))["id"]
    for _ in range(10):
        st = api("GET", cont, fields="status_code").get("status_code")
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram não processou a arte: {st}")
        time.sleep(30)
    pub = api("POST", f"{conta}/media_publish", creation_id=cont)
    print("Postado no Instagram:", p["titulo"], pub.get("id"))


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    produtos = ordenar([p for p in db["produtos"] if p.get("link") and p.get("ativo", True) and p.get("img")])
    if "--previa" in sys.argv:
        for p in produtos[:3]:
            print(legenda(p), "\n", "-" * 40)
        return
    if not os.environ.get("IG_TOKEN", "").strip():
        print("IG_TOKEN ainda não configurado: nada postado.")
        return
    escolher_api()
    renovar_token()
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}
    feitos = estado.get("ig_postados", [])
    pendentes = [p for p in produtos if p["id"] not in feitos]
    if not pendentes:
        feitos, pendentes = [], produtos
    ult = estado.get("ig_ultimo_nicho", "")
    pendentes = sorted(pendentes, key=lambda p: 1 if p.get("nicho") == ult else 0)
    if not pendentes:
        print("Nenhuma oferta ativa.")
        return
    p = pendentes[0]
    postar(p)
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}  # relê: o push acima pode ter trazido mudanças
    estado["ig_postados"] = feitos + [p["id"]]
    estado["ig_ultimo_nicho"] = p.get("nicho", "")
    ESTADO.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
