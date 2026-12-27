"""Vídeo vertical 1080x1920 de um produto, ou de uma lista numerada, (TikTok e Reels), com movimento de câmera sobre a foto do anúncio.
Uso: unico.py repo_dir audio_dir saida.mp4   (lê reels/pedido.json, "tipo": "unico")

pedido["cenas"]: uma por fala (t0.wav, t1.wav...). Campos:
  linhas  texto grande (até 2 linhas)        sub  linha menor
  de/ate  recorte da foto [cx, cy, largura], de 0 a 1, no começo e no fim da cena
  id      oferta (ou "viagem": destino) da cena, quando o vídeo tem várias; num = número na foto
  tipo    "preco" (mostra o preço) ou "final" (recibo com a busca no site)
Área segura do TikTok: nada importante abaixo de y=1560 nem à direita de x=930 na metade de baixo.
"""
import io, json, os, subprocess, sys, time, wave
from pathlib import Path
from PIL import Image, ImageDraw

REPO, AUD, OUT = map(Path, sys.argv[1:4])
sys.path.insert(0, str(REPO.resolve()))
from arte import brl, desconto, fonte, mono, ticket  # noqa: E402

W, H, FPS, HF = 1080, 1920, 30, 1190  # HF = altura da foto
AM, PAPEL, PRETO, VERM = "#ffd21f", "#fffdf6", "#111111", "#d7261e"
pedido = json.loads((REPO / "reels" / os.environ.get("PEDIDO", "pedido.json")).read_text(encoding="utf-8"))
db = {x["id"]: x for x in json.loads((REPO / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
if pedido.get("viagens"):
    pac = {x["destino"]: x for x in json.loads((REPO / "viagens.json").read_text(encoding="utf-8"))["pacotes"]}
    db.update({k: {**pac[k], "img": pac[k]["foto"]["src"]} for k in pedido["viagens"]})
p = db[(pedido["ids"] or pedido["viagens"])[0]]


def foto(q):
    if len(sys.argv) > 4:  # foto local, só para prévia
        return Image.open(sys.argv[4]).convert("RGB")
    import requests
    for espera in (10, 45, 120, 240, 0):  # a Wikimedia limita pedidos vindos do GitHub (429)
        r = requests.get(q["img"], timeout=30, headers={"User-Agent": "video-builder/1.0" if "wikimedia" in q["img"] else "Mozilla/5.0"})
        if r.status_code != 429:
            break
        pede = r.headers.get("Retry-After", "")
        time.sleep(min(max(espera, int(pede) if pede.isdigit() else 0), 300) if espera else 0)
    r.raise_for_status()  # sem foto não tem vídeo
    im = Image.open(io.BytesIO(r.content))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
    return im.convert("RGB")


def inteira(im):
    """Produto inteiro no quadro: completa os lados com branco até a proporção da área da foto."""
    fw, fh = im.size
    w, h = max(fw, round(fh * W / HF)), max(fh, round(fw * HF / W))
    q = Image.new("RGB", (round(w * 1.04), round(h * 1.04)), "white")
    q.paste(im, ((q.width - fw) // 2, (q.height - fh) // 2))
    return q


FOTOS = {}


def preparar(c):
    """Guarda em c["_foto"] a foto da cena. Sem "de"/"ate", usa a foto inteira com aproximação lenta."""
    k = c.get("id") or pedido["ids"][0]
    if k not in FOTOS:
        FOTOS[k] = foto(db[k])
    c["_foto"] = FOTOS[k]
    if "de" not in c:
        if not c.get("viagem"):
            c["_foto"] = inteira(FOTOS[k])
        c["de"], c["ate"] = [0.5, 0.5, 1], [0.5, 0.5, 0.9]
    if c.get("viagem"):
        f = db[k]["foto"]
        c["credito"] = f"Foto: {f['autor']}, {f['licenca']}"


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def recorte(FOTO, a, b, t):
    """Quadro da foto no instante t (0 a 1), sem sair da borda."""
    fw, fh = FOTO.size
    k = t * t * (3 - 2 * t)
    cx, cy, lg = (a[i] + (b[i] - a[i]) * k for i in range(3))
    w = min(lg * fw, fw, fh * W / HF)
    h = w * HF / W
    x = min(max(cx * fw - w / 2, 0), fw - w)
    y = min(max(cy * fh - h / 2, 0), fh - h)
    return FOTO.resize((W, HF), Image.BICUBIC, box=(x, y, x + w, y + h))


def camada():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def cabe(d, t, peso, tam, larg, estreita=80):
    f = fonte(peso, tam, estreita)
    while d.textlength(t, font=f) > larg:
        tam -= 2
        f = fonte(peso, tam, estreita)
    return f


def marca(img, c={}):
    d = ImageDraw.Draw(img)
    if c.get("num"):
        d.ellipse([60, 1030, 200, 1170], fill=VERM)
        d.text((130, 1101), str(c["num"]), font=fonte(800, 100, 90), fill="#ffffff", anchor="mm")
    if c.get("credito"):
        f = fonte(500, 24, 90)
        tw = d.textlength(c["credito"], font=f)
        d.rectangle([W - tw - 40, 1146, W, HF], fill=PRETO)
        d.text((W - 20, 1168), c["credito"], font=f, fill="#ffffff", anchor="rm")
    d.rounded_rectangle([50, 150, 398, 230], radius=18, fill=PRETO)
    ticket(img, 62, 158, 64)
    d.text((138, 190), "Vale o Cupom", font=fonte(600, 38, 88), fill="#ffffff", anchor="lm")


def textos(c):
    a, b = camada(), camada()
    d = ImageDraw.Draw(a)
    if c.get("tipo") == "preco":
        ant = brl(p["antigo"])
        fa = fonte(500, 60, 88)
        d.text((60, 1262), ant, font=fa, fill=PRETO, anchor="lm")
        aw = d.textlength(ant, font=fa)
        d.line([54, 1264, 66 + aw, 1264], fill=VERM, width=7)
        t = f"-{desconto(p)}%"
        ft = fonte(800, 60, 80)
        tw = d.textlength(t, font=ft)
        d.rounded_rectangle([100 + aw, 1218, 148 + aw + tw, 1308], radius=16, fill=PRETO)
        d.text((124 + aw + tw / 2, 1263), t, font=ft, fill="#ffffff", anchor="mm")
        d = ImageDraw.Draw(b)
        f = cabe(d, brl(p["preco"]), 800, 236, 850, 72)
        d.text((54, 1484), brl(p["preco"]), font=f, fill=VERM, anchor="ls")
        d.text((60, 1556), c["sub"], font=fonte(500, 38, 92), fill=PRETO, anchor="lm")
        return [(a, 0.0, 50), (b, 0.25, 90)]
    f = min((cabe(d, t, 800, 118, 860) for t in c["linhas"]), key=lambda f: f.size)
    y = 1230
    for t in c["linhas"]:
        d.text((58, y), t, font=f, fill=PRETO)
        y += int(f.size * 1.04)
    d = ImageDraw.Draw(b)
    fs = cabe(d, c["sub"], 600, 56, 800, 88)
    sw = d.textlength(c["sub"], font=fs)
    d.rounded_rectangle([58, y + 26, 58 + sw + 56, y + 116], radius=18, fill=PRETO)
    d.text((86, y + 71), c["sub"], font=fs, fill="#ffffff", anchor="lm")
    return [(a, 0.0, 50), (b, 0.3, 50)]


def final(c):
    """Fundo amarelo: endereço do site e caixa de busca, porque link no TikTok nem sempre é clicável."""
    bg = Image.new("RGB", (W, H), AM)
    d = ImageDraw.Draw(bg)
    marca(bg)
    a, b, e = camada(), camada(), camada()
    d = ImageDraw.Draw(a)
    tit = c.get("titulo", "Quer ver a sua?")
    d.text((60, 330), tit, font=cabe(d, tit, 800, 130, 870), fill=PRETO)
    x0, x1, topo, base = 60, 930, 540, 1190
    n = 20
    passo = (x1 - x0) / n
    d.polygon([(x0, topo), (x1, topo), (x1, base)] + [(x1 - i * passo, base + (26 if i % 2 else 0)) for i in range(1, n)] + [(x0, base)], fill=PAPEL)
    d.rounded_rectangle([x0 - 24, topo - 26, x1 + 24, topo + 26], radius=26, fill=PRETO)
    d.text((110, 640), "1. Entre no site", font=fonte(600, 52, 90), fill=PRETO, anchor="lm")
    d.text((110, 735), "valeocupom.com.br", font=cabe(d, "valeocupom.com.br", 800, 100, 770), fill=VERM, anchor="lm")
    d = ImageDraw.Draw(b)
    if c.get("votos"):
        d.text((110, 900), "2. Comente o número", font=fonte(600, 52, 90), fill=PRETO, anchor="lm")
        for i in range(c["votos"]):
            x = 175 + i * 190
            d.ellipse([x - 65, 960, x + 65, 1090], fill=VERM)
            d.text((x, 1026), str(i + 1), font=fonte(800, 92, 90), fill="#ffffff", anchor="mm")
    else:
        d.text((110, 900), c.get("passo2", "2. Busque por"), font=fonte(600, 52, 90), fill=PRETO, anchor="lm")
        d.rounded_rectangle([110, 960, 880, 1090], radius=24, fill="#ffffff", outline=PRETO, width=6)
        d.ellipse([146, 998, 190, 1042], outline=PRETO, width=7)
        d.line([184, 1036, 204, 1056], fill=PRETO, width=9)
        caixa = c.get("caixa") or pedido["busca"]
        d.text((234, 1024), caixa, font=cabe(d, caixa, 700, 74, 610, 86), fill=PRETO, anchor="lm")
    d = ImageDraw.Draw(e)
    f = cabe(d, max(c["linhas"], key=len), 800, 96, 860)
    y = 1300
    for t in c["linhas"]:
        d.text((60, y), t, font=f, fill=PRETO)
        y += int(f.size * 1.06)
    if c.get("aviso"):
        d.text((60, y + 34), c["aviso"], font=cabe(d, c["aviso"], 500, 40, 860, 90), fill=PRETO, anchor="lm")
    return bg, [(a, 0.0, 60), (b, 0.5, 60), (e, 1.6, 60)]


def dur(k):
    with wave.open(str(AUD / f"t{k}.wav")) as w:
        return w.getnframes() / w.getframerate()


cenas = pedido["cenas"]
for c in cenas:
    if c.get("tipo") != "final":
        preparar(c)
GAP = 0.12
duracoes = [dur(k) + 2 * GAP for k in range(len(cenas))]
duracoes[-1] += 0.9
(OUT.parent / "tempos.json").write_text(json.dumps({"duracoes": duracoes, "gap": GAP}))
print("duracoes", [round(x, 2) for x in duracoes], "total", round(sum(duracoes), 2))
proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                         "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(OUT.with_suffix(".video.mp4"))],
                        stdin=subprocess.PIPE)
for k, (c, dr) in enumerate(zip(cenas, duracoes)):
    fim = c.get("tipo") == "final"
    bg, cams = final(c) if fim else (Image.new("RGB", (W, H), AM), textos(c))
    nf = round(dr * FPS)
    for fr in range(nf):
        t = fr / FPS
        img = bg.copy()
        if not fim:
            img.paste(recorte(c["_foto"], c["de"], c["ate"], fr / max(1, nf - 1)), (0, 0))
            marca(img, c)
        for lay, atraso, dy in cams:
            e = 1 if k == 0 else ease((t - atraso) / 0.3)  # a 1ª cena já abre com o texto na tela (vira a capa)
            if e <= 0:
                continue
            if e < 1:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v, e=e: int(v * e)))
            img.paste(lay, (0, int(dy * (1 - e))), lay)
        proc.stdin.write(img.tobytes())
proc.stdin.close()
if proc.wait():
    sys.exit("ffmpeg falhou")
