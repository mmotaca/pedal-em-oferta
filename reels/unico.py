"""Vídeo vertical 1080x1920 de UM produto só (TikTok e Reels), com movimento de câmera sobre a foto do anúncio.
Uso: unico.py repo_dir audio_dir saida.mp4   (lê reels/pedido.json, "tipo": "unico")

pedido["cenas"]: uma por fala (t0.wav, t1.wav...). Campos:
  linhas  texto grande (até 2 linhas)        sub  linha menor
  de/ate  recorte da foto [cx, cy, largura], de 0 a 1, no começo e no fim da cena
  tipo    "preco" (mostra o preço) ou "final" (recibo com a busca no site)
  clipe   {"url": arquivo .mp4 de videos.pexels.com, "ini": segundo inicial}: cena real em tela cheia no lugar da foto.
          Só banco com licença comercial (nunca vídeo de anúncio ou de outra pessoa). Leva o selo "Cena ilustrativa".
Área segura do TikTok: nada importante abaixo de y=1560 nem à direita de x=930 na metade de baixo.
"""
import io, json, subprocess, sys, wave
from pathlib import Path
from PIL import Image, ImageDraw

REPO, AUD, OUT = map(Path, sys.argv[1:4])
sys.path.insert(0, str(REPO.resolve()))
from arte import brl, desconto, fonte, mono, ticket  # noqa: E402

W, H, FPS, HF = 1080, 1920, 30, 1190  # HF = altura da foto
AM, PAPEL, PRETO, VERM = "#ffd21f", "#fffdf6", "#111111", "#d7261e"
pedido = json.loads((REPO / "reels" / "pedido.json").read_text(encoding="utf-8"))
p = next(x for x in json.loads((REPO / "ofertas.json").read_text(encoding="utf-8"))["produtos"] if x["id"] == pedido["ids"][0])


def foto():
    if len(sys.argv) > 4:  # foto local, só para prévia
        return Image.open(sys.argv[4]).convert("RGB")
    import requests
    r = requests.get(p["img"], timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()  # sem foto não tem vídeo
    return Image.open(io.BytesIO(r.content)).convert("RGB")


FOTO = foto()
CHAMADA = pedido.get("chamada", "Quer ver a sua?")


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def recorte(a, b, t):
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


def marca(img):
    d = ImageDraw.Draw(img)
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
    clipe = bool(c.get("clipe"))
    f = min((cabe(d, t, 800, 118, 860) for t in c["linhas"]), key=lambda f: f.size)
    y = 1230
    for t in c["linhas"]:
        d.text((58, y), t, font=f, fill="#ffffff" if clipe else PRETO)
        y += int(f.size * 1.04)
    d = ImageDraw.Draw(b)
    fs = cabe(d, c["sub"], 600, 56, 800, 88)
    sw = d.textlength(c["sub"], font=fs)
    d.rounded_rectangle([58, y + 26, 58 + sw + 56, y + 116], radius=18, fill=AM if clipe else PRETO)
    d.text((86, y + 71), c["sub"], font=fs, fill=PRETO if clipe else "#ffffff", anchor="lm")
    return [(a, 0.0, 50), (b, 0.3, 50)]


def final(c):
    """Fundo amarelo: endereço do site e caixa de busca, porque link no TikTok nem sempre é clicável."""
    bg = Image.new("RGB", (W, H), AM)
    d = ImageDraw.Draw(bg)
    marca(bg)
    a, b, e = camada(), camada(), camada()
    d = ImageDraw.Draw(a)
    d.text((60, 330), CHAMADA, font=cabe(d, CHAMADA, 800, 130, 900), fill=PRETO)
    x0, x1, topo, base = 60, 930, 540, 1190
    n = 20
    passo = (x1 - x0) / n
    d.polygon([(x0, topo), (x1, topo), (x1, base)] + [(x1 - i * passo, base + (26 if i % 2 else 0)) for i in range(1, n)] + [(x0, base)], fill=PAPEL)
    d.rounded_rectangle([x0 - 24, topo - 26, x1 + 24, topo + 26], radius=26, fill=PRETO)
    d.text((110, 640), "1. Entre no site", font=fonte(600, 52, 90), fill=PRETO, anchor="lm")
    d.text((110, 735), "valeocupom.com.br", font=cabe(d, "valeocupom.com.br", 800, 100, 770), fill=VERM, anchor="lm")
    d = ImageDraw.Draw(b)
    d.text((110, 900), "2. Busque por", font=fonte(600, 52, 90), fill=PRETO, anchor="lm")
    d.rounded_rectangle([110, 960, 880, 1090], radius=24, fill="#ffffff", outline=PRETO, width=6)
    d.ellipse([146, 998, 190, 1042], outline=PRETO, width=7)
    d.line([184, 1036, 204, 1056], fill=PRETO, width=9)
    d.text((234, 1024), pedido["busca"], font=fonte(700, 74, 86), fill=PRETO, anchor="lm")
    d = ImageDraw.Draw(e)
    f = cabe(d, max(c["linhas"], key=len), 800, 96, 860)
    y = 1300
    for t in c["linhas"]:
        d.text((60, y), t, font=f, fill=PRETO)
        y += int(f.size * 1.06)
    return bg, [(a, 0.0, 60), (b, 0.5, 60), (e, 1.6, 60)]


def baixar(url):
    import requests
    from urllib.parse import urlparse
    if urlparse(url).scheme != "https" or urlparse(url).hostname != "videos.pexels.com":
        sys.exit(f"clipe fora do banco permitido: {url}")
    arq = OUT.parent / Path(urlparse(url).path).name
    if not arq.exists():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        arq.write_bytes(r.content)
    return arq


def quadros(c, nf):
    """Quadros do clipe em tela cheia; repete o último se o clipe acabar antes da fala."""
    arq = baixar(c["clipe"]["url"])
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(c["clipe"].get("ini", 0)), "-i", str(arq), "-an",
                           "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                           "-frames:v", str(nf), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    img = None
    for _ in range(nf):
        b = pr.stdout.read(W * H * 3)
        if len(b) == W * H * 3:
            img = Image.frombytes("RGB", (W, H), b)
        if img is None:
            sys.exit(f"clipe sem quadros: {arq.name}")
        yield img.copy()
    pr.stdout.close()
    pr.wait()


def sombra():
    """Escurece a parte de baixo para o texto branco ficar legível sobre o clipe."""
    m = Image.new("L", (1, H))
    m.putdata([int(205 * max(0.0, min(1.0, (y - 900) / 420))) for y in range(H)])
    s = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    s.putalpha(m.resize((W, H)))
    d = ImageDraw.Draw(s)
    d.text((60, 268), "Cena ilustrativa", font=fonte(600, 34, 92), fill="#ffffff", anchor="lm", stroke_width=3, stroke_fill="#000000")
    return s


def dur(k):
    with wave.open(str(AUD / f"t{k}.wav")) as w:
        return w.getnframes() / w.getframerate()


cenas = pedido["cenas"]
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
    clipe = quadros(c, nf) if c.get("clipe") else None
    escuro = sombra() if clipe else None
    for fr in range(nf):
        t = fr / FPS
        img = next(clipe) if clipe else bg.copy()
        if clipe:
            img.paste(escuro, (0, 0), escuro)
            marca(img)
        elif not fim:
            img.paste(recorte(c["de"], c["ate"], fr / max(1, nf - 1)), (0, 0))
            marca(img)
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
