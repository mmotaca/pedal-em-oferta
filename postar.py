"""Robô do canal Vale o Cupom (antigo Pedal em Oferta): posta 1 oferta por execução no Telegram.

Roda no GitHub Actions nos horários do arquivo .github/workflows/postar.yml.
Prioridade: ofertas com cupom primeiro, depois maior desconto, depois destaques.
Variedade: não repete o nicho nem a categoria da oferta anterior quando há outra opção.
Quando todas já foram postadas, começa um novo ciclo.

Variáveis: TELEGRAM_TOKEN (segredo), TELEGRAM_CANAL (ex.: @valeocupom), SITE_URL (opcional).
Uso local para conferir o texto sem postar:  python3 postar.py --previa
"""
import html
import io
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
ESTADO = BASE / "estado.json"


def brl(v):
    s = f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + s


def na_loja(loja):
    """'no Mercado Livre', 'na Shopee'."""
    loja = loja or "Mercado Livre"
    return ("na " if loja in ("Shopee", "Amazon", "Magalu") else "no ") + html.escape(loja)


def desconto(p):
    try:
        a, n = float(p.get("antigo") or 0), float(p.get("preco") or 0)
        return round((1 - n / a) * 100) if a > n > 0 else 0
    except (TypeError, ValueError):
        return 0


def ordenar(produtos):
    return sorted(
        produtos,
        key=lambda p: (0 if p.get("cupom") else 1, -desconto(p), 0 if p.get("dest") else 1),
    )


def link(p):
    """Amazon: garante a tag de afiliado no link (encurtador de terceiros é proibido pela Amazon)."""
    u = p["link"]
    if p.get("loja") == "Amazon" and "tag=" not in u:
        u += ("&" if "?" in u else "?") + "tag=valeocupom-20"
    return u


def legenda(p):
    t = html.escape(p["titulo"])
    emoji = {"Esporte e ciclismo": "🚴", "Calçados e roupas": "👟", "Beleza": "💄", "Bebês e brinquedos": "🧸", "Casa": "🏠"}.get(p.get("nicho", "Esporte e ciclismo"), "🏷️")
    linhas = [f"{emoji} <b>{t}</b>", ""]
    d = desconto(p)
    if not p.get("preco"):  # Amazon sem API: a regra do Associados não deixa mostrar preço
        linhas.append("💰 Veja o preço atualizado na página da loja")
    elif d:
        linhas.append(f"<s>{brl(p['antigo'])}</s> ➜ <b>{brl(p['preco'])}</b> ({d}% OFF)")
    else:
        linhas.append(f"<b>{brl(p['preco'])}</b>")
    if p.get("cupom"):
        c = p["cupom"].strip()
        if c.lower().startswith("ative"):
            linhas.append("🎟️ Tem cupom: ative no anúncio antes de comprar")
        else:
            linhas.append(f"🎟️ Cupom: <code>{html.escape(c)}</code>")
    if p.get("desc"):
        linhas += ["", html.escape(p["desc"])]
    linhas += ["", f"👉 <a href=\"{html.escape(link(p), quote=True)}\">Ver oferta {na_loja(p.get('loja'))}</a>"]
    if p.get("loja") == "Amazon":
        linhas += ["", "<i>Como associado da Amazon, ganho com compras qualificadas, sem custo extra pra você.</i>"]
    else:
        linhas += ["", "<i>Preço e cupom podem mudar a qualquer momento. Link de afiliado: posso ganhar comissão, sem custo extra pra você.</i>"]
    return "\n".join(linhas)


def botoes(p):
    linhas = [[{"text": "🛒 Ver oferta", "url": link(p)}]]
    site = os.environ.get("SITE_URL", "").strip()
    if site:
        linhas.append([{"text": "📋 Todas as ofertas", "url": site}])
    return json.dumps({"inline_keyboard": linhas})


def baixar_foto(url):
    """Baixa a foto e converte para JPG (o Telegram não aceita bem .webp como foto)."""
    import requests
    from PIL import Image

    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    out.seek(0)
    return out


def enviar(p):
    import requests

    token = os.environ["TELEGRAM_TOKEN"].strip()
    canal = os.environ["TELEGRAM_CANAL"].strip()
    api = f"https://api.telegram.org/bot{token}"
    dados = {"chat_id": canal, "caption": legenda(p), "parse_mode": "HTML", "reply_markup": botoes(p)}
    try:
        if not p.get("img"):
            raise ValueError("oferta sem foto")
        foto = baixar_foto(p["img"])
        r = requests.post(f"{api}/sendPhoto", data=dados, files={"photo": ("oferta.jpg", foto, "image/jpeg")}, timeout=60)
    except Exception as e:  # foto falhou: manda só o texto
        print("Foto falhou, enviando só texto:", e)
        dados = {"chat_id": canal, "text": legenda(p), "parse_mode": "HTML", "reply_markup": botoes(p)}
        r = requests.post(f"{api}/sendMessage", data=dados, timeout=60)
    resp = r.json()
    if not resp.get("ok"):
        sys.exit(f"Telegram recusou: {resp}")
    print("Postado:", p["titulo"])


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    produtos = ordenar([p for p in db["produtos"] if p.get("link") and p.get("titulo") and p.get("ativo", True)])
    if "--previa" in sys.argv:
        for p in produtos:
            print(legenda(p), "\n", "-" * 40)
        return
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {"postados": [], "ciclo": 1}
    pendentes = [p for p in produtos if p["id"] not in estado["postados"]]
    if not pendentes:
        estado.update({"postados": [], "ciclo": estado.get("ciclo", 1) + 1})
        pendentes = produtos
    # variedade: primeiro outro nicho; dentro do mesmo nicho, outra categoria (nunca 2 iguais seguidas se houver opção)
    ult = estado.get("ultimo_nicho", "")
    ult_cat = estado.get("ultima_cat")
    if ult_cat is None and estado["postados"]:  # estado antigo: descobre a categoria da última postada
        ult_cat = next((p.get("cat", "") for p in db["produtos"] if p["id"] == estado["postados"][-1]), "")
    pendentes = sorted(
        pendentes,
        key=lambda p: (1 if p.get("nicho", "Esporte e ciclismo") == ult else 0, 1 if p.get("cat", "") == ult_cat else 0),
    )
    pedida = os.environ.get("OFERTA_ID", "").strip()
    if pedida:  # divulgação pedida: só essa oferta, sem trocar por outra se ela tiver caído
        pendentes = [p for p in produtos if p["id"] == pedida]
    if not os.environ.get("TELEGRAM_TOKEN", "").strip() or not os.environ.get("TELEGRAM_CANAL", "").strip():
        print("TELEGRAM_TOKEN ou TELEGRAM_CANAL ainda não configurados: nada postado.")
        return
    from verificar import aplicar, checar

    escolhido = None
    for p in pendentes[:6]:  # confere o preço na hora; se a oferta caiu, pula para a próxima
        if p.get("loja") == "Amazon":  # servidor não abre a Amazon; a revisão logada confere
            escolhido = p
            break
        if p.get("loja") == "Shopee":
            from shopee import conferir
            print("Conferindo:", p["titulo"], "->", conferir(p))
        else:
            print("Conferindo:", p["titulo"], "->", aplicar(p, checar(p["link"])))
        if p.get("ativo", True):
            escolhido = p
            break
        estado["postados"].append(p["id"])
    OFERTAS.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    if escolhido:
        enviar(escolhido)
        if escolhido["id"] not in estado["postados"]:
            estado["postados"].append(escolhido["id"])
        estado["ultimo_nicho"] = escolhido.get("nicho", "Esporte e ciclismo")
        estado["ultima_cat"] = escolhido.get("cat", "")
    else:
        print("Nenhuma oferta válida para postar agora.")
    ESTADO.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
