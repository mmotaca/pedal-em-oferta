"""Monta o Reels 1080x1920 de ofertas: capa, uma cena por oferta, final.
Uso: reels.py repo_dir audio_dir saida.mp4 "linha 1 da capa" "linha 2 da capa" id1 id2 ...
Narração: audio_dir/t0.wav (capa), t1..tN (ofertas), t{N+1} (final). Fotos baixadas do anúncio.
"""
import json, subprocess, sys, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO, AUD, OUT = map(Path, sys.argv[1:4])
CAPA1, CAPA2 = sys.argv[4:6]
IDS = sys.argv[6:]
W, H, FPS = 1080, 1920, 30
BG, CARD, INK, T2, T3, AC, AC2, LINE = "#f7f4ee", "#fdfbf7", "#1f1b16", "#5e554a", "#7b7266", "#c4470f", "#a83c0c", "#e4ddd2"


def fonte(peso, tam):
    f = ImageFont.truetype(str(REPO / "fontes" / "InstrumentSans.ttf"), tam)
    try:
        f.set_variation_by_axes([100, peso])
    except Exception:
        pass
    return f


def mono(tam):
    return ImageFont.truetype(str(REPO / "fontes" / "IBMPlexMono-Medium.ttf"), tam)


def brl(v):
    s = f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + (s[:-3] if s.endswith(",00") else s)


def desconto(p):
    a, n = float(p.get("antigo") or 0), float(p.get("preco") or 0)
    return round((1 - n / a) * 100) if a > n > 0 else 0


def quebrar(d, texto, f, larg, maxl):
    linhas, atual = [], ""
    for pal in texto.split():
        t = (atual + " " + pal).strip()
        if d.textlength(t, font=f) <= larg:
            atual = t
        else:
            linhas.append(atual); atual = pal
    linhas.append(atual)
    return linhas[:maxl]


def ticket(d, x, y, s, cor=AC, fundo=INK):
    d.rounded_rectangle([x, y, x + s, y + s * 0.62], radius=s * 0.1, fill=cor)
    r = s * 0.12
    for cx in (x, x + s):
        d.ellipse([cx - r, y + s * 0.31 - r, cx + r, y + s * 0.31 + r], fill=fundo)
    for i in range(5):
        yy = y + s * 0.08 + i * s * 0.1
        d.line([x + s * 0.66, yy, x + s * 0.66, yy + s * 0.05], fill=CARD, width=max(2, int(s * 0.05)))


def baixar_foto(p):
    try:
        import io, requests
        r = requests.get(p["img"], timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGBA")
    except Exception as e:
        print("Foto não baixou:", p["id"], e)
        return None


def dur_wav(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def camada():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# ---------- cenas: (fundo, [(camada, atraso, deslocamento_y)]) ----------
def cena_capa(ps):
    bg = Image.new("RGBA", (W, H), INK)
    d = ImageDraw.Draw(bg)
    ticket(d, 90, 250, 110)
    d.text((230, 284), "Vale o Cupom", font=fonte(500, 52), fill="#f7f4ee", anchor="lm")
    a = camada(); d = ImageDraw.Draw(a)
    f1 = fonte(600, 132)
    while d.textlength(CAPA1, font=f1) > W - 180:
        f1 = fonte(600, f1.size - 6)
    d.text((90, 560), CAPA1, font=f1, fill="#ffffff")
    f2 = fonte(600, 170)
    while d.textlength(CAPA2, font=f2) > W - 180:
        f2 = fonte(600, f2.size - 6)
    d.text((90, 730), CAPA2, font=f2, fill="#e8a07c")
    b = camada(); d = ImageDraw.Draw(b)
    maxdc = max(desconto(p) for p in ps)
    txt = f"até {maxdc}% OFF"
    f = fonte(600, 64)
    tw = d.textlength(txt, font=f)
    d.rounded_rectangle([90, 990, 90 + tw + 80, 1100], radius=55, fill=AC)
    d.text((90 + 40 + tw / 2, 1045), txt, font=f, fill="#ffffff", anchor="mm")
    d.text((90, 1190), "no Mercado Livre", font=mono(50), fill="#c9bfb2")
    return bg, [(a, 0.0, 70), (b, 0.25, 70)]


def cena_oferta(p, i, total):
    bg = Image.new("RGBA", (W, H), BG)
    d = ImageDraw.Draw(bg)
    d.rectangle([0, 0, W, 230], fill=INK)
    ticket(d, 70, 120, 74)
    d.text((165, 143), "Vale o Cupom", font=fonte(500, 42), fill="#f7f4ee", anchor="lm")
    d.text((W - 70, 143), f"{i}/{total}", font=mono(42), fill="#e8a07c", anchor="rm")
    # foto
    a = camada(); d = ImageDraw.Draw(a)
    caixa = (70, 290, W - 70, 1040)
    d.rounded_rectangle(caixa, radius=36, fill="#ffffff", outline=LINE, width=3)
    foto = baixar_foto(p)
    bw, bh = caixa[2] - caixa[0] - 100, caixa[3] - caixa[1] - 100
    if foto is not None:
        foto.thumbnail((bw, bh))
        a.alpha_composite(foto, (caixa[0] + 50 + (bw - foto.width) // 2, caixa[1] + 50 + (bh - foto.height) // 2))
    else:
        cx, cy = (caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2
        d.rounded_rectangle([cx - 150, cy - 210, cx + 150, cy + 170], radius=30, fill="#efe8dc")
        d.rounded_rectangle([cx - 110, cy - 250, cx + 110, cy - 190], radius=14, fill="#d9cfbf")
        d.text((cx, cy - 20), "FOTO", font=mono(46), fill=T3, anchor="mm")
        d.text((cx, cy + 260), "foto do produto entra aqui", font=fonte(400, 36), fill=T3, anchor="mm")
    dc = desconto(p)
    if dc:
        f = fonte(600, 58); t = f"-{dc}%"
        lw = d.textlength(t, font=f) + 60
        d.rounded_rectangle([caixa[0] + 34, caixa[1] + 34, caixa[0] + 34 + lw, caixa[1] + 134], radius=50, fill=AC)
        d.text((caixa[0] + 34 + lw / 2, caixa[1] + 84), t, font=f, fill="#ffffff", anchor="mm")
    # texto
    b = camada(); d = ImageDraw.Draw(b)
    y = 1090
    ft = fonte(500, 56)
    for linha in quebrar(d, p["titulo"], ft, W - 140, 2):
        d.text((70, y), linha, font=ft, fill=INK); y += 70
    y += 20
    if dc:
        fa = fonte(400, 54); antigo = brl(p["antigo"])
        d.text((70, y), antigo, font=fa, fill=T3)
        aw = d.textlength(antigo, font=fa)
        d.line([66, y + 34, 74 + aw, y + 34], fill=T3, width=5)
        y += 70
    c = camada(); d = ImageDraw.Draw(c)
    d.text((64, y), brl(p["preco"]), font=fonte(600, 150), fill=AC2)
    y += 200
    if p.get("cupom"):
        txt, cor, fundo = "TEM CUPOM · ative no anúncio", AC2, "#fbeee6"
    else:
        txt, cor, fundo = "Preço de hoje no Mercado Livre", T2, "#efe8dc"
    fc = mono(36); tw = d.textlength(txt, font=fc)
    d.rounded_rectangle([70, y, 70 + tw + 70, y + 84], radius=18, fill=fundo, outline=cor if p.get("cupom") else None, width=3)
    d.text((105, y + 42), txt, font=fc, fill=cor, anchor="lm")
    return bg, [(a, 0.0, 60), (b, 0.12, 60), (c, 0.3, 40)]


def cena_final():
    bg = Image.new("RGBA", (W, H), AC)
    a = camada(); d = ImageDraw.Draw(a)
    ticket(d, W // 2 - 110, 520, 220, cor="#ffffff", fundo=AC)
    for k in range(5):  # picote em laranja sobre o ticket branco
        yy = 520 + 220 * 0.08 + k * 220 * 0.1
        d.line([W // 2 - 110 + 220 * 0.66, yy, W // 2 - 110 + 220 * 0.66, yy + 11], fill=AC, width=11)
    d.text((W // 2, 900), "Link na bio", font=fonte(600, 140), fill="#ffffff", anchor="mm")
    b = camada(); d = ImageDraw.Draw(b)
    f = mono(66); t = "valeocupom.com.br"; tw = d.textlength(t, font=f)
    d.rounded_rectangle([W // 2 - tw / 2 - 50, 1030, W // 2 + tw / 2 + 50, 1150], radius=24, fill=INK)
    d.text((W // 2, 1090), t, font=f, fill="#ffffff", anchor="mm")
    d.text((W // 2, 1260), "Siga @valeocupom para mais ofertas", font=fonte(500, 48), fill="#fff3ea", anchor="mm")
    return bg, [(a, 0.0, 60), (b, 0.2, 50)]


db = {p["id"]: p for p in json.loads((REPO / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
ps = [db[i] for i in IDS]
cenas = [cena_capa(ps)] + [cena_oferta(p, k + 1, len(ps)) for k, p in enumerate(ps)] + [cena_final()]
falas = [dur_wav(AUD / f"t{k}.wav") for k in range(len(cenas))]
GAP = 0.15
duracoes = [max(2.8 if 0 < k < len(cenas) - 1 else 2.4, f + 2 * GAP) for k, f in enumerate(falas)]
duracoes[-1] = falas[-1] + 0.7
print("duracoes", [round(x, 2) for x in duracoes], "total", round(sum(duracoes), 2))
(OUT.parent / "tempos.json").write_text(json.dumps({"duracoes": duracoes, "gap": GAP}))

proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                         "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", str(OUT.with_suffix(".video.mp4"))],
                        stdin=subprocess.PIPE)
for (bg, camadas), dur in zip(cenas, duracoes):
    nf = round(dur * FPS)
    for fr in range(nf):
        t = fr / FPS
        img = bg.copy()
        for lay, atraso, dy in camadas:
            e = ease((t - atraso) / 0.4)
            if e <= 0:
                continue
            l = lay if e >= 1 else lay.copy()
            if e < 1:
                al = l.getchannel("A").point(lambda v, e=e: int(v * e))
                l.putalpha(al)
            img.alpha_composite(l, (0, int(dy * (1 - e))))
        proc.stdin.write(img.convert("RGB").tobytes())
proc.stdin.close(); proc.wait()
