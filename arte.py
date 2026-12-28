"""Gera a arte 1080x1350 (JPEG) de uma oferta para o Instagram.

Uso local:  python3 arte.py ml25   (salva em ig/ml25.jpg)
Fonte: Archivo (licença OFL), na pasta fontes/. Logo: fontes/logo-mark.png (recibo com %, o mesmo do site).
"""
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
W, H = 1080, 1350
BG, CARD, INK, T2, T3, AC, AC2, LINE = "#f3f3f1", "#ffffff", "#141414", "#4f4f4f", "#6b6b6b", "#c2410c", "#a8380a", "#e2e2de"
CLARO, OK = "#ff9a62", "#1f7a4d"


def fonte(peso, tam, largura=100):
    """Archivo variável: peso 400 a 700, largura 62 a 125 (72 = estreita, para preços)."""
    f = ImageFont.truetype(str(BASE / "fontes" / "Archivo.ttf"), tam)
    try:
        f.set_variation_by_axes([peso, largura])
    except Exception:
        pass
    return f


def mono(tam):
    return fonte(500, tam)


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


def ticket(img, x, y, s):
    """Logo do Vale o Cupom: recibo com % (fontes/logo-mark.png, fundo transparente)."""
    m = Image.open(BASE / "fontes" / "logo-mark.png").convert("RGBA").resize((int(s), int(s)), Image.LANCZOS)
    img.paste(m, (int(x), int(y)), m)


def foto_produto(p):
    try:
        import requests
        ua = "ValeOCupomBot/1.0 (+https://valeocupom.com.br)" if "wikimedia.org" in p["img"] else "Mozilla/5.0"  # a Wikimedia pede robô identificado
        r = requests.get(p["img"], timeout=30, headers={"User-Agent": ua})
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception as e:
        print("Foto não baixou:", e)
        return None


def gerar(p, foto=None, rodape="Link na bio"):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # topo
    d.rectangle([0, 0, W, 120], fill=INK)
    ticket(img, 44, 16, 88)
    d.text((144, 60), "Vale o Cupom", font=fonte(600, 42, 88), fill="#ffffff", anchor="lm")
    nicho = p.get("nicho") or ""
    if nicho:
        d.text((W - 56, 60), nicho, font=fonte(400, 30), fill="#b5b5b5", anchor="rm")
    # foto
    caixa = (56, 160, W - 56, 760)
    d.rounded_rectangle(caixa, radius=28, fill="#ffffff")
    foto = foto if foto is not None else foto_produto(p)
    if foto is not None:
        bw, bh = caixa[2] - caixa[0] - 80, caixa[3] - caixa[1] - 80
        foto.thumbnail((bw, bh))
        img.paste(foto, (caixa[0] + 40 + (bw - foto.width) // 2, caixa[1] + 40 + (bh - foto.height) // 2))
    dc = desconto(p)
    if dc:
        f = fonte(700, 44, 80)
        t = f"−{dc}%"
        lw = d.textlength(t, font=f) + 40
        d.rounded_rectangle([caixa[0] + 28, caixa[1] + 28, caixa[0] + 28 + lw, caixa[1] + 96], radius=14, fill=INK)
        d.text((caixa[0] + 28 + lw / 2, caixa[1] + 62), t, font=f, fill="#ffffff", anchor="mm")
    # título
    y = 810
    ft = fonte(500, 48)
    for linha in quebrar(d, p["titulo"], ft, W - 112, 2):
        d.text((56, y), linha, font=ft, fill=INK)
        y += 62
    # preço
    y += 22
    # preço de encarte: "R$" e centavos menores, número grande e estreito
    reais, _, cent = brl(p["preco"])[3:].partition(",")
    cent = cent or "00"  # brl() tira o ",00" dos preços redondos
    fr, fn, fc_ = fonte(600, 46, 80), fonte(700, 124, 72), fonte(700, 62, 72)
    base = y + 112
    d.text((56, base), "R$", font=fr, fill=INK, anchor="ls")
    x = 56 + d.textlength("R$", font=fr) + 10
    d.text((x, base), reais, font=fn, fill=INK, anchor="ls")
    x += d.textlength(reais, font=fn)
    d.text((x, base), "," + cent, font=fc_, fill=INK, anchor="ls")
    x += d.textlength("," + cent, font=fc_) + 28
    if dc:
        fa = fonte(400, 40)
        antigo = brl(p["antigo"])
        d.text((x, y + 52), antigo, font=fa, fill=T3)
        aw = d.textlength(antigo, font=fa)
        d.line([x, y + 76, x + aw, y + 76], fill=T3, width=3)
    y += 150
    # cupom
    if p.get("cupom"):
        fc = fonte(600, 36)
        txt = "Tem cupom · ative no anúncio"
        tw = d.textlength(txt, font=fc)
        box = [56, int(y), int(56 + tw + 64), int(y + 72)]
        d.rounded_rectangle(box, radius=14, fill=AC)
        d.text((box[0] + 32, y + 36), txt, font=fc, fill="#ffffff", anchor="lm")
    # rodapé
    d.rectangle([0, H - 110, W, H], fill=INK)
    d.text((56, H - 55), rodape, font=fonte(600, 38), fill="#ffffff", anchor="lm")
    d.text((W - 56, H - 55), "valeocupom.com.br", font=mono(32), fill=CLARO, anchor="rm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, optimize=True)
    return out.getvalue()


def dica(titulo, itens, marca):
    """Arte de dica ou pergunta (sem produto): recibo sobre o amarelo do site. Usada nas páginas do Facebook."""
    AM, PAPEL, PRETO, VERM = "#ffd21f", "#fffdf6", "#111111", "#d7261e"
    img = Image.new("RGB", (W, H), AM)
    d = ImageDraw.Draw(img)
    ft = fonte(800, 104, 80)
    y = 84
    linhas, larg = quebrar(d, titulo, ft, W - 160, 3), W - 160
    while len(linhas) > 1 and larg > 400 and len(quebrar(d, titulo, ft, larg - 20, 9)) == len(linhas):
        larg -= 20  # equilibra as linhas, sem deixar uma palavra sozinha embaixo
    for linha in quebrar(d, titulo, ft, larg, 3):
        d.text((80, y), linha, font=ft, fill=PRETO)
        y += 106
    # recibo: impressora em cima, papel com serrilha embaixo
    topo, base, x0, x1 = y + 66, H - 80, 100, W - 100
    dentes = 22
    passo = (x1 - x0) / dentes
    d.polygon([(x0, topo), (x1, topo), (x1, base)] + [(x1 - i * passo, base + (26 if i % 2 else 0)) for i in range(1, dentes)] + [(x0, base)], fill=PAPEL)
    d.rounded_rectangle([x0 - 30, topo - 30, x1 + 30, topo + 30], radius=30, fill=PRETO)
    area = (topo + 60, base - 120)
    passo_y = min(132, (area[1] - area[0]) / len(itens))
    tam = 54
    fm = ImageFont.truetype(str(BASE / "fontes" / "IBMPlexMono-Medium.ttf"), tam)
    while max(d.textlength(t, font=fm) for t in itens) > x1 - x0 - 150:
        tam -= 1
        fm = ImageFont.truetype(str(BASE / "fontes" / "IBMPlexMono-Medium.ttf"), tam)
    yy = area[0] + ((area[1] - area[0]) - passo_y * len(itens)) / 2 + passo_y / 2
    for t in itens:
        d.rounded_rectangle([x0 + 50, yy - 9, x0 + 68, yy + 9], radius=3, fill=VERM)
        d.text((x0 + 100, yy), t, font=fm, fill=PRETO, anchor="lm")
        yy += passo_y
    for x in range(x0 + 50, x1 - 50, 20):
        d.line([x, base - 108, x + 11, base - 108], fill=PRETO, width=4)
    d.text((x0 + 50, base - 56), marca, font=fonte(800, 40, 88), fill=VERM, anchor="lm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92, optimize=True)
    return out.getvalue()


def viagem(x, foto, marca):
    """Arte de pacote ou eSIM: foto grande do destino, preço em destaque e recibo no estilo do site (viagens_fb.py)."""
    from viagens_fb import periodo, reais, usd

    AM, PAPEL, PRETO, VERM = "#ffd21f", "#fffdf6", "#111111", "#d7261e"
    pacote, alt = x["tipo"] == "pacote", 790
    img = Image.new("RGB", (W, H), AM)
    k = max(W / foto.width, alt / foto.height)
    f = foto.resize((round(foto.width * k) + 1, round(foto.height * k) + 1), Image.LANCZOS)
    x0, y0 = (f.width - W) // 2, (f.height - alt) // 2
    img.paste(f.crop((x0, y0, x0 + W, y0 + alt)), (0, 0))
    d = ImageDraw.Draw(img)
    selo, fs = ("Voo + hotel" if pacote else "Internet no exterior"), fonte(800, 46, 80)
    d.rounded_rectangle([56, 56, 56 + d.textlength(selo, font=fs) + 56, 136], radius=16, fill=AM)
    d.text((84, 96), selo, font=fs, fill=PRETO, anchor="lm")
    # recibo por cima da foto
    d.rounded_rectangle([40, 640, W - 40, 696], radius=28, fill=PRETO)
    dentes, a, b, base = 24, 72, W - 72, H - 62
    passo = (b - a) / dentes
    d.polygon([(a, 668), (b, 668), (b, base)] + [(b - i * passo, base + (24 if i % 2 else 0)) for i in range(1, dentes)] + [(a, base)], fill=PAPEL)
    d.rectangle([a, 668, b, 696], fill=PRETO)
    nome, tam = x["destino"] if pacote else x["nome"], 118
    while d.textlength(nome, font=fonte(800, tam, 78)) > b - a - 100:
        tam -= 2
    d.text((a + 48, 780), nome, font=fonte(800, tam, 78), fill=PRETO, anchor="lm")
    fm = lambda t: ImageFont.truetype(str(BASE / "fontes" / "IBMPlexMono-Medium.ttf"), t)
    linhas = ([f"{x['noites']} noites, {periodo(x)}", "Saindo de São Paulo", "Com café da manhã" if x.get("cafe") else f"Hotel nota {str(x['nota']).replace('.', ',')}"]
              if pacote else ["eSIM: sem trocar de chip", "Instale antes de viajar", f"5 GB por 30 dias: {usd(x['gb5'])}"])
    y = 884
    for t in linhas:
        d.text((a + 48, y), t, font=fm(40), fill=PRETO, anchor="lm")
        y += 56
    for z in range(a + 48, b - 48, 20):
        d.line([z, 1034, z + 11, 1034], fill=PRETO, width=4)
    cifra, valor = ("R$", reais(x["preco"])[3:]) if pacote else ("US$", usd(x["gb1"])[4:])
    d.text((a + 48, 1180), cifra, font=fonte(700, 54, 80), fill=VERM, anchor="ls")
    z = a + 48 + d.textlength(cifra, font=fonte(700, 54, 80)) + 12
    d.text((z, 1180), valor, font=fonte(800, 160, 72), fill=VERM, anchor="ls")
    z += d.textlength(valor, font=fonte(800, 160, 72)) + 30
    if pacote and x.get("antigo") and x["antigo"] > x["preco"]:
        fa, t = fonte(500, 42, 88), reais(x["antigo"])
        d.text((z, 1080), t, font=fa, fill=T2, anchor="lm")
        d.line([z, 1081, z + d.textlength(t, font=fa), 1081], fill=T2, width=3)
    d.text((z, 1128), "por pessoa," if pacote else "1 GB", font=fonte(600, 38, 88), fill=PRETO, anchor="lm")
    d.text((z, 1168), "mais taxas" if pacote else "por 7 dias", font=fonte(600, 38, 88), fill=PRETO, anchor="lm")
    d.text((a + 48, 1246), marca, font=fonte(800, 36, 84), fill=PRETO, anchor="lm")
    d.text((b - 48, 1246), "Link no texto do post", font=fonte(600, 32, 88), fill=PRETO, anchor="rm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92, optimize=True)
    return out.getvalue()


def capa(ps, subtitulo):
    """Capa do carrossel "Top 5 da semana"."""
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    ticket(img, 44, 40, 112)
    d.text((172, 96), "Vale o Cupom", font=fonte(600, 46, 88), fill="#ffffff", anchor="lm")
    d.text((56, 250), "Top 5", font=fonte(700, 170, 80), fill="#ffffff")
    d.text((56, 430), "da semana", font=fonte(600, 84, 88), fill=CLARO)
    d.text((56, 540), subtitulo, font=mono(30), fill="#b5b5b5")
    y = 640
    for i, p in enumerate(ps, 1):
        d.line([56, y, W - 56, y], fill="#333333", width=2)
        d.text((56, y + 46), f"{i}", font=fonte(700, 44, 72), fill=CLARO, anchor="lm")
        t = quebrar(d, p["titulo"], fonte(500, 36), 640, 1)[0]
        d.text((116, y + 46), t, font=fonte(500, 36), fill="#ffffff", anchor="lm")
        dc = desconto(p)
        d.text((W - 56, y + 46), f"-{dc}%" if dc else brl(p["preco"]), font=fonte(700, 40, 72), fill=CLARO, anchor="rm")
        y += 92
    d.text((56, H - 70), "Arraste para ver", font=fonte(500, 36), fill="#ffffff", anchor="lm")
    d.text((W - 56, H - 70), "valeocupom.com.br", font=mono(32), fill=CLARO, anchor="rm")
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
