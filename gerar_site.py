"""Gera o site vitrine (site/index.html) a partir de ofertas.json. O GitHub Pages (site.yml) roda isto a cada atualização."""
import html
import json
from pathlib import Path

from postar import brl, desconto, ordenar

BASE = Path(__file__).resolve().parent
db = json.loads((BASE / "ofertas.json").read_text(encoding="utf-8"))
cfg = db.get("cfg", {})
produtos = ordenar([p for p in db["produtos"] if p.get("link") and p.get("titulo") and p.get("ativo", True) and p.get("preco") and p.get("nicho", "Esporte e ciclismo") == "Esporte e ciclismo"])
e = lambda s: html.escape(str(s or ""), quote=True)
nome = cfg.get("nome") or "Pedal em Oferta"
cor = cfg.get("cor") or "#0b6e4f"
tele = cfg.get("tele", "").strip()
whats = cfg.get("whats", "").strip()
insta = cfg.get("insta", "").strip()
atualizado = max((p.get("data", "") for p in produtos), default="")

cats = []
for p in produtos:
    if p.get("cat") and p["cat"] not in cats:
        cats.append(p["cat"])

cards = []
for p in produtos:
    d = desconto(p)
    cupom = ""
    if p.get("cupom"):
        c = p["cupom"].strip()
        cupom = '<span class="cupom">🎟️ ' + ("Cupom: ative no anúncio" if c.lower().startswith("ative") else "Cupom: " + e(c)) + "</span>"
    antigo = f'<s>{brl(p["antigo"])}</s>' if d else ""
    selo = f'<span class="off">-{d}%</span>' if d else ""
    cards.append(f"""
  <a class="card" data-cat="{e(p.get('cat'))}" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">
    <div class="foto">{selo}<img src="{e(p.get('img'))}" alt="{e(p['titulo'])}" loading="lazy"></div>
    <div class="info">
      <h3>{e(p['titulo'])}</h3>
      <div class="preco">{antigo}<b>{brl(p['preco'])}</b></div>
      {cupom}
      <span class="btn">Ver no Mercado Livre</span>
    </div>
  </a>""")

links = ""
if whats:
    links += f'<a class="social wa" href="{e(whats)}" target="_blank" rel="noopener">Seguir no WhatsApp</a>'
if tele:
    links += f'<a class="social tg" href="{e(tele)}" target="_blank" rel="noopener">Entrar no canal do Telegram</a>'
if insta:
    links += f'<a class="social ig" href="{e(insta)}" target="_blank" rel="noopener">Instagram</a>'

filtros = '<button class="f on" data-c="">Todas</button>' + "".join(f'<button class="f" data-c="{e(c)}">{e(c)}</button>' for c in cats)

pagina = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(nome)}: ofertas de ciclismo e esporte</title>
<meta name="description" content="{e(cfg.get('desc'))}">
<meta property="og:title" content="{e(nome)}">
<meta property="og:description" content="{e(cfg.get('slogan'))}">
<link rel="icon" href="logo.png">
<style>
:root {{ --cor: {cor}; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; background: #f4f6f5; color: #1c2321; }}
header {{ background: var(--cor); color: #fff; text-align: center; padding: 28px 16px 22px; }}
header img {{ width: 84px; height: 84px; border-radius: 50%; border: 3px solid #fff; background: #fff; }}
header h1 {{ margin: 10px 0 4px; font-size: 1.6rem; }}
header p {{ margin: 0 auto; max-width: 520px; opacity: .92; }}
.sociais {{ display: flex; gap: 10px; justify-content: center; flex-wrap: wrap; margin-top: 16px; }}
.social {{ background: #fff; color: var(--cor); font-weight: 700; padding: 11px 18px; border-radius: 999px; text-decoration: none; }}
.filtros {{ display: flex; gap: 8px; overflow-x: auto; padding: 14px 16px; max-width: 1100px; margin: 0 auto; }}
.f {{ flex: none; border: 1px solid #cfd8d4; background: #fff; border-radius: 999px; padding: 7px 14px; font-size: .9rem; cursor: pointer; }}
.f.on {{ background: var(--cor); color: #fff; border-color: var(--cor); }}
main {{ max-width: 1100px; margin: 0 auto; padding: 0 16px 24px; display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); }}
.card {{ background: #fff; border-radius: 12px; overflow: hidden; text-decoration: none; color: inherit; display: flex; flex-direction: column; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
.foto {{ position: relative; aspect-ratio: 1; background: #fff; display: flex; align-items: center; justify-content: center; }}
.foto img {{ max-width: 90%; max-height: 90%; object-fit: contain; }}
.off {{ position: absolute; top: 10px; left: 10px; background: #e4352b; color: #fff; font-weight: 700; font-size: .85rem; padding: 3px 8px; border-radius: 6px; }}
.info {{ padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 6px; flex: 1; }}
.info h3 {{ font-size: .95rem; font-weight: 500; margin: 0; line-height: 1.3; }}
.preco s {{ color: #7a8580; font-size: .85rem; margin-right: 6px; }}
.preco b {{ font-size: 1.25rem; }}
.cupom {{ color: #0a7a3d; font-size: .85rem; font-weight: 600; }}
.btn {{ margin-top: auto; background: var(--cor); color: #fff; text-align: center; padding: 9px; border-radius: 8px; font-weight: 600; }}
footer {{ max-width: 800px; margin: 0 auto; padding: 10px 16px 40px; color: #5b6661; font-size: .85rem; text-align: center; }}
</style>
</head>
<body>
<header>
  <img src="logo.png" alt="{e(nome)}">
  <h1>{e(nome)}</h1>
  <p>{e(cfg.get('slogan'))}</p>
  <div class="sociais">{links}</div>
</header>
<nav class="filtros">{filtros}</nav>
<main>{''.join(cards)}
</main>
<footer>
  <p>Preços e cupons conferidos em {e(atualizado)} e podem mudar a qualquer momento. Confira o valor final na página do Mercado Livre antes de comprar.</p>
  <p><b>{e(nome)}</b> participa do Programa de Afiliados do Mercado Livre. Ao comprar pelos nossos links podemos receber uma comissão, sem custo extra para você.</p>
</footer>
<script>
document.querySelectorAll('.f').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.f').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('.card').forEach(c => c.style.display = (!b.dataset.c || c.dataset.cat === b.dataset.c) ? '' : 'none');
}});
</script>
</body>
</html>
"""
(BASE / "site").mkdir(exist_ok=True)
(BASE / "site" / "index.html").write_text(pagina, encoding="utf-8")
print(f"Site gerado com {len(produtos)} ofertas")
