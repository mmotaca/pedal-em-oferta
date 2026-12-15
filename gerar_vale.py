"""Gera o site Vale o Cupom (pasta vale/) a partir de ofertas.json.
O Cloudflare Pages roda: python3 gerar_vale.py  (pasta de saída: vale)
Cada oferta pode ter "nicho" e "loja"; sem isso, entra em "Esporte e ciclismo" / "Mercado Livre"."""
import html
import json
import shutil
from datetime import date
from pathlib import Path

from postar import brl, desconto, ordenar

BASE = Path(__file__).resolve().parent
OUT = BASE / "vale"
SITE = "https://valeocupom.com.br"
NOME = "Vale o Cupom"
SLOGAN = "Ofertas conferidas, com cupom, em vários nichos"
NICHOS = ["Esporte e ciclismo", "Casa", "Ferramentas", "Eletrônicos", "Moda", "Beleza", "Bebês e brinquedos"]

db = json.loads((BASE / "ofertas.json").read_text(encoding="utf-8"))
cfg = db.get("cfg", {})
produtos = ordenar([p for p in db["produtos"] if p.get("link") and p.get("titulo") and p.get("ativo", True)])
for p in produtos:
    p.setdefault("nicho", "Esporte e ciclismo")
    p.setdefault("loja", "Mercado Livre")
e = lambda s: html.escape(str(s or ""), quote=True)
hoje = date.today().isoformat()
atualizado = max((p.get("data", "") for p in produtos), default="")
nichos_usados = [n for n in NICHOS if any(p["nicho"] == n for p in produtos)]

TICKET = '<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true"><path fill="#e8590c" d="M4 9a3 3 0 0 1 3-3h18a3 3 0 0 1 3 3v3a4 4 0 0 0 0 8v3a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-3a4 4 0 0 0 0-8z"/><path stroke="#fff" stroke-width="2" stroke-dasharray="2 2" d="M20 8v16"/><path fill="#fff" d="M9 13h7v2H9zm0 4h5v2H9z"/></svg>'

CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f2ee;color:#1d1b18}
a{color:inherit}header{background:#1d1b18;color:#fff;position:sticky;top:0;z-index:5}
.top{max-width:1080px;margin:auto;display:flex;gap:16px;align-items:center;padding:10px 16px}
.logo{display:flex;gap:8px;align-items:center;text-decoration:none;font-weight:800;font-size:20px;white-space:nowrap}
.logo span{color:#ffb38a}#busca{flex:1;min-width:0;padding:9px 12px;border-radius:8px;border:0;font-size:15px}
.nichos{max-width:1080px;margin:auto;display:flex;gap:6px;overflow-x:auto;padding:0 16px 10px}
.nichos a,.abas button{flex:none;border:1px solid #444;border-radius:20px;padding:5px 12px;font-size:14px;text-decoration:none;background:none;color:#ddd;cursor:pointer}
.nichos a.on{background:#e8590c;border-color:#e8590c;color:#fff}
main{max-width:1080px;margin:auto;padding:16px;display:grid;grid-template-columns:1fr 280px;gap:20px}
.abas{display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap}.abas button{color:#333;border-color:#ccc;background:#fff}.abas button.on{background:#1d1b18;color:#fff;border-color:#1d1b18}
.oferta{display:grid;grid-template-columns:120px 1fr;gap:14px;background:#fff;border-radius:10px;padding:12px;margin-bottom:10px;border:1px solid #e6e1d8}
.oferta img{width:120px;height:120px;object-fit:contain;background:#fff}
.meta{font-size:13px;color:#6b655c;display:flex;gap:8px;flex-wrap:wrap}.loja{font-weight:600;color:#1d1b18}
.oferta h2{font-size:17px;margin:4px 0 6px;line-height:1.3}.oferta h2 a{text-decoration:none}.oferta h2 a:hover{text-decoration:underline}
.preco{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.preco b{font-size:22px;color:#0b6e4f}.preco s{color:#8a8378;font-size:14px}
.off{background:#0b6e4f;color:#fff;border-radius:4px;padding:1px 6px;font-size:13px;font-weight:700}
.cupom{display:inline-block;margin-top:6px;border:1.5px dashed #e8590c;color:#b8430a;border-radius:6px;padding:2px 8px;font-size:13px;font-weight:600}
.acoes{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
.btn{background:#e8590c;color:#fff;text-decoration:none;font-weight:700;border-radius:8px;padding:8px 14px;font-size:14px}
.btn2{color:#1d1b18;text-decoration:none;border:1px solid #ccc;border-radius:8px;padding:8px 12px;font-size:14px}
aside .box{background:#fff;border:1px solid #e6e1d8;border-radius:10px;padding:14px;margin-bottom:12px;font-size:14px}
aside h3{margin:0 0 8px;font-size:16px}.social{display:block;margin:6px 0;padding:8px;border-radius:8px;text-align:center;text-decoration:none;color:#fff;font-weight:600}
.wa{background:#1f9e55}.tg{background:#2481cc}
footer{max-width:1080px;margin:10px auto 30px;padding:0 16px;font-size:13px;color:#6b655c}
.review{background:#fff;border:1px solid #e6e1d8;border-radius:10px;padding:18px}.review img{max-width:100%;height:260px;object-fit:contain;display:block;margin:auto}
.pc{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pc ul{padding-left:18px;margin:4px 0}
.vazio{padding:20px;text-align:center;color:#6b655c}
@media(max-width:800px){main{grid-template-columns:1fr}.oferta{grid-template-columns:88px 1fr}.oferta img{width:88px;height:88px}.pc{grid-template-columns:1fr}.logo b{display:none}}
"""


def pagina(titulo, descricao, url, corpo, nicho_on="", busca=True, extra_head=""):
    nav = f'<a href="/" class="{"on" if not nicho_on else ""}">Todas</a>' + "".join(
        f'<a href="/{slug(n)}/" class="{"on" if n == nicho_on else ""}">{e(n)}</a>' for n in nichos_usados)
    caixa = '<input id="busca" type="search" placeholder="Buscar oferta..." aria-label="Buscar">' if busca else '<span style="flex:1"></span>'
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title><meta name="description" content="{e(descricao)}"><link rel="canonical" href="{SITE}{url}">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(descricao)}"><meta property="og:url" content="{SITE}{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">{extra_head}
<style>{CSS}</style></head><body>
<header><div class="top"><a class="logo" href="/">{TICKET}<b>Vale o <span>Cupom</span></b></a>{caixa}</div>
<nav class="nichos">{nav}</nav></header>
{corpo}
<footer><p>Preços, estoque e cupons podem mudar a qualquer momento. Confira sempre na página da loja antes de comprar. Ofertas conferidas pela última vez em {e(atualizado)}.</p>
<p>Somos afiliados: quando você compra pelos nossos links, podemos receber uma comissão da loja, sem custo extra para você. <a href="/privacidade/">Política de privacidade</a></p></footer>
</body></html>"""


def slug(t):
    import re, unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def cupom_txt(p):
    c = (p.get("cupom") or "").strip()
    if not c:
        return ""
    return "Cupom: ative no anúncio" if c.lower().startswith("ative") else "Cupom: " + c


def card(p):
    d = desconto(p)
    antigo = f'<s>{brl(p["antigo"])}</s>' if d else ""
    selo = f'<span class="off">-{d}%</span>' if d else ""
    cup = f'<span class="cupom">🎟️ {e(cupom_txt(p))}</span>' if p.get("cupom") else ""
    busca = e((p["titulo"] + " " + p.get("cat", "") + " " + p["nicho"]).lower())
    return f"""<article class="oferta" data-b="{busca}" data-d="{d or 0}" data-c="{1 if p.get('cupom') else 0}" data-t="{p.get('criado', 0)}" data-dest="{1 if p.get('dest') else 0}">
<a href="/oferta/{e(p['slug'])}/"><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}" loading="lazy"></a>
<div><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span>conferido {e(p.get('data'))}</span></div>
<h2><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a></h2>
<div class="preco"><b>{brl(p['preco'])}</b>{antigo}{selo}</div>{cup}
<div class="acoes"><a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Pegar oferta</a><a class="btn2" href="/oferta/{e(p['slug'])}/">Vale a pena?</a></div></div></article>"""


def lateral():
    s = ""
    if cfg.get("whats"):
        s += f'<a class="social wa" href="{e(cfg["whats"])}" target="_blank" rel="noopener">Canal no WhatsApp</a>'
    if cfg.get("tele"):
        s += f'<a class="social tg" href="{e(cfg["tele"])}" target="_blank" rel="noopener">Canal no Telegram</a>'
    return f"""<aside><div class="box"><h3>Receba as ofertas</h3><p>As melhores ofertas também saem nos nossos canais, várias vezes por dia.</p>{s}</div>
<div class="box"><h3>Como funciona</h3><p>Escolhemos ofertas com cupom ou desconto real, conferimos o anúncio e explicamos se vale a pena. O preço final é sempre o da loja.</p></div></aside>"""


JS = """<script>
const L=document.getElementById('lista'),q=document.getElementById('busca'),cs=[...L.querySelectorAll('.oferta')];
function f(){const t=(q.value||'').toLowerCase();let n=0;cs.forEach(c=>{const ok=c.dataset.b.includes(t)&&(!window.soCupom||c.dataset.c=='1');c.style.display=ok?'':'none';if(ok)n++});document.getElementById('vazio').style.display=n?'none':''}
q.addEventListener('input',f);
document.querySelectorAll('.abas button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.abas button').forEach(x=>x.classList.remove('on'));b.classList.add('on');const k=b.dataset.k;window.soCupom=k=='c';
const ord={dest:(a,b)=>b.dataset.dest-a.dataset.dest,t:(a,b)=>b.dataset.t-a.dataset.t,d:(a,b)=>b.dataset.d-a.dataset.d,c:(a,b)=>b.dataset.d-a.dataset.d}[k];cs.sort(ord).forEach(c=>L.appendChild(c));f()});
</script>"""


def lista(ps, titulo, descricao, url, nicho=""):
    abas = '<div class="abas"><button class="on" data-k="dest">Destaques</button><button data-k="t">Mais recentes</button><button data-k="d">Maior desconto</button><button data-k="c">Só com cupom</button></div>'
    corpo = f"""<main><section><h1 style="font-size:20px;margin:0 0 10px">{e(titulo)}</h1>{abas}<div id="lista">{''.join(card(p) for p in ps)}</div>
<p id="vazio" class="vazio" style="display:none">Nenhuma oferta encontrada.</p></section>{lateral()}</main>{JS}"""
    return pagina(f"{titulo} | {NOME}", descricao, url, corpo, nicho)


def review(p):
    d = desconto(p)
    li = lambda t: "".join(f"<li>{e(x)}</li>" for x in (t or "").split("\n") if x.strip())
    cup = f'<span class="cupom">🎟️ {e(cupom_txt(p))}</span>' if p.get("cupom") else ""
    antigo = f'<s>{brl(p["antigo"])}</s><span class="off">-{d}%</span>' if d else ""
    ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": p["titulo"], "image": p.get("img"),
                     "description": p.get("desc", ""), "offers": {"@type": "Offer", "price": round(p["preco"], 2),
                     "priceCurrency": "BRL", "url": p["link"], "availability": "https://schema.org/InStock"}}, ensure_ascii=False)
    corpo = f"""<main><article class="review"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span>conferido {e(p.get('data'))}</span></div>
<h1 style="font-size:22px">{e(p['titulo'])}: vale a pena?</h1><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}">
<div class="preco" style="margin:12px 0"><b>{brl(p['preco'])}</b>{antigo}</div>{cup}
<p>{e(p.get('desc'))}</p><div class="pc"><div><h3>Pontos fortes</h3><ul>{li(p.get('pros'))}</ul></div><div><h3>Atenção</h3><ul>{li(p.get('contras'))}</ul></div></div>
<div class="acoes"><a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Ir para a loja ({e(p['loja'])})</a></div>
<p class="meta" style="margin-top:14px">Preço visto em {e(p.get('data'))}. Pode mudar a qualquer momento; o valor final é o da loja.</p></article>{lateral()}</main>"""
    return pagina(f"{p['titulo']}: vale a pena? | {NOME}", (p.get("desc") or p["titulo"])[:155], f"/oferta/{p['slug']}/", corpo,
                  p["nicho"], busca=False, extra_head=f'<script type="application/ld+json">{ld}</script>')


PRIV = """<main><article class="review"><h1>Política de privacidade</h1>
<p><b>Resumo:</b> o Vale o Cupom não pede cadastro, não tem formulários e não coleta seus dados pessoais.</p>
<h3>Links de afiliado</h3><p>Os botões das ofertas levam para lojas parceiras (como o Mercado Livre) por links de afiliado. Ao clicar, a loja pode gravar cookies no seu navegador para saber que a visita veio daqui e nos pagar uma comissão se você comprar. Esses cookies e qualquer dado da compra ficam com a loja, de acordo com a política de privacidade dela. Você não paga nada a mais por isso.</p>
<h3>Hospedagem</h3><p>O site é hospedado na Cloudflare, que pode registrar dados técnicos de acesso (como endereço IP e navegador) para segurança e funcionamento, conforme a política dela. Não usamos esses dados para identificar você.</p>
<h3>Canais de ofertas</h3><p>Se você seguir nossos canais no WhatsApp ou Telegram, seus dados ficam com essas plataformas. Não temos acesso ao seu número.</p>
<h3>Mudanças</h3><p>Se um dia passarmos a coletar algum dado (por exemplo, e-mail para receber ofertas), vamos pedir seu consentimento antes e atualizar esta página.</p>
<p>Última atualização: """ + date.today().strftime("%d/%m/%Y") + """.</p></article>""" + "{lat}</main>"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    urls = ["/", "/privacidade/"]
    (OUT / "index.html").write_text(lista(produtos, "Ofertas com cupom de hoje", SLOGAN + ". Preço conferido e review de cada oferta.", "/"), encoding="utf-8")
    for n in nichos_usados:
        ps = [p for p in produtos if p["nicho"] == n]
        (OUT / slug(n)).mkdir()
        (OUT / slug(n) / "index.html").write_text(lista(ps, f"Ofertas de {n}", f"Cupons e ofertas de {n} conferidos.", f"/{slug(n)}/", n), encoding="utf-8")
        urls.append(f"/{slug(n)}/")
    for p in produtos:
        d = OUT / "oferta" / p["slug"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(review(p), encoding="utf-8")
        urls.append(f"/oferta/{p['slug']}/")
    (OUT / "privacidade").mkdir()
    (OUT / "privacidade" / "index.html").write_text(pagina(f"Política de privacidade | {NOME}", "Como o Vale o Cupom trata seus dados.", "/privacidade/", PRIV.format(lat=lateral()), busca=False), encoding="utf-8")
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{hoje}</lastmod></url>" for u in urls) + "</urlset>\n", encoding="utf-8")
    (OUT / "favicon.svg").write_text(TICKET.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" '), encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (OUT / "404.html").write_text(pagina(f"Página não encontrada | {NOME}", "", "/404", '<main><section class="vazio"><h1>Essa oferta não existe mais</h1><p><a class="btn" href="/">Ver ofertas de hoje</a></p></section></main>', busca=False), encoding="utf-8")
    print(f"vale/: {len(produtos)} ofertas, {len(urls)} páginas")


if __name__ == "__main__":
    main()
