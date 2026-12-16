"""Gera a arte 1080x1350 (JPEG) de uma oferta para o Instagram.

Uso local:  python3 arte.py ml25   (salva em ig/ml25.jpg)
Fontes: Instrument Sans e IBM Plex Mono (licença OFL), na pasta fontes/.
"""
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
W, H = 1080, 1350
BG, CARD, INK, T2, T3, AC, AC2, LINE = "#f7f4ee", "#fdfbf7", "#1f1b16", "#5e554a", "#7b7266", "#c4470f", "#a83c0c", "#e4ddd2"


def fonte(peso, tam):
    f = ImageFont.truetype(str(BASE / "fontes" / "InstrumentSans.ttf"), tam)
    try:
        f.set_variation_by_axes([100, peso])
    except Exception:
        pass
    return f


def mono(tam):
    return ImageFont.truetype(str(BASE / "fontes" / "IBMPlexMono-Medium.ttf"), tam)


def brl(v):
    s = f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + (s[:-3] if s.endswith(",00") else s)


def desconto(p):
    a, n = float(p.get("antigo") or 0), float(p.get("preco") or 0)
    return round((1 - n / a) * 100) if a > n > 0 else 0


def quebrar(d, texto, f, larg, max_linhas):
    linhas, atual = [], ""
    for pal in texto.split():
        t = (atual + " " + pal).strip()
        if d.textlength(t, font=f) <= larg:
            atual = t
        else:
            linhas.append(atual)
            atual = pal
    linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        while d.textlength(linhas[-1] + "…", font=f) > larg:
            linhas[-1] = linhas[-1].rsplit(" ", 1)[0]
        linhas[-1] += "…"
    return linhas


def ticket(d, x, y, s):
    """Logo do Vale o Cupom: ticket laranja com picote."""
    d.rounded_rectangle([x, y, x + s, y + s * 0.62], radius=s * 0.1, fill=AC)
    r = s * 0.12
    for cx in (x, x + s):
        d.ellipse([cx - r, y + s * 0.31 - r, cx + r, y + s * 0.31 + r], fill=INK)
    for i in range(5):
        yy = y + s * 0.08 + i * s * 0.1
        d.line([x + s * 0.66, yy, x + s * 0.66, yy + s * 0.05], fill=CARD, width=max(2, int(s * 0.05)))


def foto_produto(p):
    try:
        import requests
        r = requests.get(p["img"], timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception as e:
        print("Foto não baixou:", e)
        return None


def gerar(p, foto=None):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # topo
    d.rectangle([0, 0, W, 120], fill=INK)
    ticket(d, 56, 38, 72)
    d.text((148, 60), "Vale o Cupom", font=fonte(500, 40), fill="#f7f4ee", anchor="lm")
    nicho = p.get("nicho") or ""
    if nicho:
        d.text((W - 56, 60), nicho, font=fonte(400, 30), fill="#c9bfb2", anchor="rm")
    # foto
    caixa = (56, 160, W - 56, 760)
    d.rounded_rectangle(caixa, radius=28, fill="#ffffff", outline=LINE, width=2)
    foto = foto if foto is not None else foto_produto(p)
    if foto is not None:
        bw, bh = caixa[2] - caixa[0] - 80, caixa[3] - caixa[1] - 80
        foto.thumbnail((bw, bh))
        img.paste(foto, (caixa[0] + 40 + (bw - foto.width) // 2, caixa[1] + 40 + (bh - foto.height) // 2))
    dc = desconto(p)
    if dc:
        f = fonte(600, 40)
        t = f"-{dc}%"
        lw = d.textlength(t, font=f) + 44
        d.rounded_rectangle([caixa[0] + 28, caixa[1] + 28, caixa[0] + 28 + lw, caixa[1] + 96], radius=34, fill=AC)
        d.text((caixa[0] + 28 + lw / 2, caixa[1] + 62), t, font=f, fill="#ffffff", anchor="mm")
    # título
    y = 810
    ft = fonte(500, 48)
    for linha in quebrar(d, p["titulo"], ft, W - 112, 2):
        d.text((56, y), linha, font=ft, fill=INK)
        y += 62
    # preço
    y += 22
    fp = fonte(600, 104)
    preco = brl(p["preco"])
    d.text((56, y), preco, font=fp, fill=AC2)
    x = 56 + d.textlength(preco, font=fp) + 28
    if dc:
        fa = fonte(400, 40)
        antigo = brl(p["antigo"])
        d.text((x, y + 52), antigo, font=fa, fill=T3)
        aw = d.textlength(antigo, font=fa)
        d.line([x, y + 76, x + aw, y + 76], fill=T3, width=3)
    y += 150
    # cupom
    if p.get("cupom"):
        fc = mono(34)
        txt = "TEM CUPOM · ative no anúncio"
        tw = d.textlength(txt, font=fc)
        box = [56, int(y), int(56 + tw + 64), int(y + 72)]
        d.rounded_rectangle(box, radius=14, fill="#fbeee6", outline=AC, width=3)
        d.text((box[0] + 32, y + 36), txt, font=fc, fill=AC2, anchor="lm")
    # rodapé
    d.rectangle([0, H - 110, W, H], fill=INK)
    d.text((56, H - 55), "Link na bio", font=fonte(600, 38), fill="#ffffff", anchor="lm")
    d.text((W - 56, H - 55), "valeocupom.com.br", font=mono(32), fill="#e8a07c", anchor="rm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, optimize=True)
    return out.getvalue()


def capa(ps, subtitulo):
    """Capa do carrossel "Top 5 da semana"."""
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    ticket(d, 56, 64, 96)
    d.text((176, 94), "Vale o Cupom", font=fonte(500, 44), fill="#f7f4ee", anchor="lm")
    d.text((56, 250), "Top 5", font=fonte(600, 150), fill="#ffffff")
    d.text((56, 420), "da semana", font=fonte(500, 84), fill="#e8a07c")
    d.text((56, 540), subtitulo, font=mono(30), fill="#c9bfb2")
    y = 640
    for i, p in enumerate(ps, 1):
        d.line([56, y, W - 56, y], fill="#3a332b", width=2)
        d.text((56, y + 46), f"{i}", font=mono(40), fill="#e8a07c", anchor="lm")
        t = quebrar(d, p["titulo"], fonte(500, 36), 640, 1)[0]
        d.text((116, y + 46), t, font=fonte(500, 36), fill="#f7f4ee", anchor="lm")
        dc = desconto(p)
        d.text((W - 56, y + 46), f"-{dc}%" if dc else brl(p["preco"]), font=mono(36), fill="#e8a07c", anchor="rm")
        y += 92
    d.text((56, H - 70), "Arraste para ver", font=fonte(500, 36), fill="#ffffff", anchor="lm")
    d.text((W - 56, H - 70), "valeocupom.com.br", font=mono(32), fill="#e8a07c", anchor="rm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, optimize=True)
    return out.getvalue()


if __name__ == "__main__":
    db = json.loads((BASE / "ofertas.json").read_text(encoding="utf-8"))
    alvo = sys.argv[1] if len(sys.argv) > 1 else None
    for p in db["produtos"]:
        if p["id"] == alvo:
            (BASE / "ig").mkdir(exist_ok=True)
            (BASE / "ig" / f"{p['id']}.jpg").write_bytes(gerar(p))
            print("ig/" + p["id"] + ".jpg")
