"""Carrossel de fotos 1080x1920 para o TikTok (ou 1080x1350 para o feed do Instagram, com --ig): capa, um produto por foto e pergunta final.
Uso: python3 carrossel/carrossel.py   (lê carrossel/pedido.json, salva em carrossel/saida/<nome>/; com --ig, em <nome>/ig/)

Área segura do TikTok: nada importante abaixo de y=1560 nem à direita de x=930 na metade de baixo.
"""
import io, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from arte import fonte, ticket  # noqa: E402

IG = "--ig" in sys.argv
W, H, HF = (1080, 1350, 760) if IG else (1080, 1920, 1130)
AM, PAPEL, PRETO, VERM = "#ffd21f", "#fffdf6", "#111111", "#d7261e"
pedido = json.loads((REPO / "carrossel/pedido.json").read_text(encoding="utf-8"))
ofertas = {p["id"]: p for p in json.loads((REPO / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
for x in [pedido["capa"], *pedido["itens"]]:
    if IG and "foco_ig" in x:
        x["foco"] = x["foco_ig"]
OUT = REPO / "carrossel/saida" / pedido["nome"]
OUT.mkdir(parents=True, exist_ok=True)


def foto(url):
    local = OUT / "fotos" / url.rsplit("/", 1)[1]
    if not local.exists():
        import requests
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        local.parent.mkdir(exist_ok=True)
        local.write_bytes(r.content)
    return Image.open(local).convert("RGB")


def imagem(it):
    """Foto do item; "zona" [x0, y0, x1, y1] (0 a 1) tira faixas brancas e textos do anúncio."""
    im = foto(it["foto"])
    if "zona" in it:
        im = im.crop([round(v * t) for v, t in zip(it["zona"], im.size * 2)])
    return im


def corte(im, w, h, foco=(0.5, 0.5)):
    k = max(w / im.width, h / im.height)
    cw, ch = w / k, h / k
    x = max(min(foco[0] * im.width - cw / 2, im.width - cw), 0)
    y = max(min(foco[1] * im.height - ch / 2, im.height - ch), 0)
    return im.resize((w, h), Image.LANCZOS, box=(x, y, min(x + cw, im.width), min(y + ch, im.height)))


def inteira(im, w, h, margem):
    fundo = Image.new("RGB", (w, h), "white")
    k = min((w - 2 * margem) / im.width, (h - 2 * margem) / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    fundo.paste(im, ((w - im.width) // 2, (h - im.height) // 2 + margem // 3))
    return fundo


def cabe(d, linhas, tam, larg, peso=700, estreita=85):
    while max(d.textlength(t, font=fonte(peso, tam, estreita)) for t in linhas) > larg:
        tam -= 2
    return fonte(peso, tam, estreita), tam


def etiqueta(d, x, y, t, tam=58, fundo=PRETO, cor="white"):
    f = fonte(700, tam, 85)
    w = d.textlength(t, font=f) + 56
    d.rounded_rectangle((x, y, x + w, y + tam * 1.62), 18, fill=fundo)
    d.text((x + 28, y + tam * 0.81), t, font=f, fill=cor, anchor="lm")
    return y + tam * 1.62


def marca(img, d, y=150):
    f = fonte(700, 38, 90)
    d.rounded_rectangle((60, y, 60 + 88 + d.textlength("Vale o Cupom", font=f) + 28, y + 76), 18, fill=PRETO)
    ticket(img, 76, y + 12, 52)
    d.text((142, y + 38), "Vale o Cupom", font=f, fill="white", anchor="lm")


def bola(d, cx, cy, r, n):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=VERM, outline="white", width=max(4, r // 12))
    d.text((cx, cy), str(n), font=fonte(700, int(r * 1.25), 90), fill="white", anchor="mm")


def salvar(img, n):
    pasta = OUT / "ig" if IG else OUT
    pasta.mkdir(exist_ok=True)
    img.save(pasta / f"foto-{n}.jpg", quality=93, subsampling=0)


def capa():
    c = pedido["capa"]
    img = Image.new("RGB", (W, H), AM)
    img.paste(corte(imagem(c), W, HF, c.get("foco", (0.5, 0.5))), (0, 0))
    if "ceu" in c:  # tira um logo cortado no canto direito do céu: espelha o céu ao lado
        x0, h = c["ceu"]
        pedaco = img.crop((2 * x0 - W, 0, x0, h)).transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(6))
        mask = Image.new("L", pedaco.size, 0)
        ImageDraw.Draw(mask).rectangle((14, -20, W, h - 14), fill=255)
        img.paste(pedaco, (x0, 0), mask.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    marca(img, d, HF - 38)
    f, tam = cabe(d, c["linhas"], 160 if IG else 190, 900)
    y = HF + 50
    for t in c["linhas"]:
        d.text((60, y), t, font=f, fill=PRETO)
        y += tam * 0.98
    y = etiqueta(d, 60, y + 24, c["etiqueta"], 60)
    d.text((60, y + 16), c["gancho"], font=cabe(d, [c["gancho"]], 46, 860, 600)[0], fill=PRETO)
    salvar(img, 1)


def item(i, it):
    p = ofertas[it["id"]]
    assert p.get("ativo") and float(p["preco"]) < it["teto"], f"conferir preço de {it['id']}: {p['preco']}"
    img = Image.new("RGB", (W, H), AM)
    im = imagem(it)
    img.paste(corte(im, W, HF, it.get("foco", (0.5, 0.5))) if it["modo"] == "corte" else inteira(im, W, HF, 90), (0, 0))
    d = ImageDraw.Draw(img)
    marca(img, d, 50 if IG else 150)
    bola(d, 140, HF, 84, i)
    f, tam = cabe(d, it["linhas"], 112, 870)
    y = HF + 98
    for t in it["linhas"]:
        d.text((60, y), t, font=f, fill=PRETO)
        y += tam * 1.02
    y = etiqueta(d, 60, y + 26, f"menos de R$ {it['teto']}", 56)
    d.text((60, y + 18), it["sub"], font=cabe(d, [it["sub"]], 42, 860, 500, 95)[0], fill=PRETO)
    salvar(img, i + 1)


def final():
    c, itens = pedido["final"], pedido["itens"]
    img = Image.new("RGB", (W, H), AM)
    d = ImageDraw.Draw(img)
    marca(img, d, 50 if IG else 150)
    f, tam = cabe(d, c["linhas"], 104 if IG else 124, 960)
    y = 155 if IG else 280
    for t in c["linhas"]:
        d.text((60, y), t, font=f, fill=PRETO)
        y += tam * 1.04
    y = int(y + (30 if IG else 50))
    lado, vao = (240 if IG else 300), 30
    for n, it in enumerate(itens):
        x = 60 + (n % 3) * (lado + vao)
        yy = y + (n // 3) * (lado + vao + 20)
        im = imagem(it)
        m = corte(im, lado, lado, it.get("foco", (0.5, 0.5))) if it["modo"] == "corte" else inteira(im, lado, lado, 22)
        mask = Image.new("L", (lado, lado), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, lado - 1, lado - 1), 28, fill=255)
        img.paste(m, (x, yy), mask)
        bola(d, x + 48, yy + lado - 40, 46, n + 1)
    y = y + 2 * (lado + vao + 20) + 20
    y = etiqueta(d, 60, y, c["etiqueta"], 62, VERM)
    d.text((60, y + 36), "Todos estão em", font=fonte(500, 46, 95), fill=PRETO)
    d.text((60, y + 88), "valeocupom.com.br", font=fonte(700, 84, 88), fill=PRETO)
    salvar(img, len(itens) + 2)


capa()
for i, it in enumerate(pedido["itens"], 1):
    item(i, it)
final()
