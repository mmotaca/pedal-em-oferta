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

TICKET = '<svg viewBox="0 0 32 32" width="24" height="24" aria-hidden="true"><path fill="#c4470f" d="M4 9a3 3 0 0 1 3-3h18a3 3 0 0 1 3 3v3a4 4 0 0 0 0 8v3a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-3a4 4 0 0 0 0-8z"/><path stroke="#fdfbf7" stroke-width="2" stroke-dasharray="2 2" d="M21 8v16"/></svg>'
# Ícones lucide (16px, traço 1.5)
I_TICKET = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2M13 17v2M13 11v2"/></svg>'
I_CHECK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>'
I_ARROW = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7h10v10M7 17 17 7"/></svg>'
I_SEARCH = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>'
FONTES = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">'

CSS = """
:root{--bg:#f7f4ee;--card:#fdfbf7;--raised:#efe9df;--line:rgba(31,27,22,.09);--t1:#1f1b16;--t2:#5e554a;--t3:#7b7266;
--ac:#c4470f;--ac2:#a83c0c;--ink:#1f1b16;--sans:'Instrument Sans',system-ui,sans-serif;--mono:'IBM Plex Mono',ui-monospace,monospace;--ease:cubic-bezier(.22,1,.36,1)}
*{box-sizing:border-box}body{margin:0;font:15px/22px var(--sans);background:var(--bg);color:var(--t1);-webkit-font-smoothing:antialiased}
a{color:inherit}.ic{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;flex:none}
header{background:var(--ink);color:#efe9de;position:sticky;top:0;z-index:5}
.top{max-width:1120px;margin:auto;display:flex;gap:24px;align-items:center;padding:0 24px;height:60px}
.logo{display:flex;gap:8px;align-items:center;text-decoration:none;font-weight:600;font-size:17px;white-space:nowrap}
.busca{flex:1;max-width:440px;margin-left:auto;display:flex;align-items:center;gap:8px;background:#2a2621;border-radius:8px;padding:0 12px;height:36px;color:#aaa398}
#busca{flex:1;min-width:0;background:none;border:0;color:#efe9de;font:14px var(--sans);outline:none}#busca::placeholder{color:#8a847a}
.busca:focus-within{box-shadow:0 0 0 2px #c4470f}
.nichos{max-width:1120px;margin:auto;display:flex;gap:4px;overflow-x:auto;padding:0 24px 12px;scrollbar-width:none}
.nichos a{flex:none;border-radius:6px;padding:4px 10px;font-size:14px;text-decoration:none;color:#aaa398;transition:color .15s var(--ease),background-color .15s var(--ease)}
.nichos a:hover{color:#efe9de}.nichos a.on{background:#2a2621;color:#efe9de}
main{max-width:1120px;margin:auto;padding:32px 24px 48px;display:grid;grid-template-columns:minmax(0,1fr) 288px;gap:32px;align-items:start}
.titulo h1{font-size:28px;line-height:1.15;font-weight:500;margin:0 0 4px;letter-spacing:-.01em}.titulo p{margin:0;color:var(--t2);font-size:14px}
.abas{display:inline-flex;max-width:100%;overflow-x:auto;scrollbar-width:none;gap:2px;background:var(--raised);padding:3px;border-radius:9px;margin:20px 0 16px}
.abas button{flex:none;white-space:nowrap;border:0;background:none;border-radius:6px;padding:5px 12px;font:500 13px var(--sans);color:var(--t2);cursor:pointer;transition:background-color .15s var(--ease),color .15s var(--ease)}
.abas button:hover{color:var(--t1)}.abas button.on{background:var(--card);color:var(--t1);box-shadow:0 1px 2px rgba(0,0,0,.06)}
.abas button:focus-visible,.btn:focus-visible,.btn2:focus-visible,.nichos a:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
#lista{display:flex;flex-direction:column;gap:12px}
.oferta{display:grid;grid-template-columns:112px 1fr 200px;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.foto{display:flex;align-items:center;justify-content:center;padding:12px;background:#fff;border-right:1px solid var(--line)}.foto img{width:88px;height:88px;object-fit:contain;display:block;margin:auto}
.corpo{padding:16px 20px;min-width:0}
.meta{font:12px/16px var(--mono);color:var(--t3);display:flex;gap:12px;flex-wrap:wrap}.loja{color:var(--t2)}
.conf{display:inline-flex;align-items:center;gap:4px;color:#3f7d58}.conf .ic{width:12px;height:12px;stroke-width:2}
.oferta h2{font-size:16px;line-height:22px;font-weight:500;margin:8px 0 0}.oferta h2 a{text-decoration:none}.oferta h2 a:hover{color:var(--ac2)}
.mais{display:inline-block;margin-top:8px;font-size:13px;color:var(--t2);text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px}.mais:hover{color:var(--t1)}
.canhoto{position:relative;border-left:1.5px dashed rgba(31,27,22,.18);padding:16px 20px;display:flex;flex-direction:column;justify-content:center;gap:4px;background:var(--card)}
.canhoto:before,.canhoto:after{content:"";position:absolute;left:-9px;width:16px;height:16px;border-radius:50%;background:var(--bg);border:1px solid var(--line)}
.canhoto:before{top:-9px}.canhoto:after{bottom:-9px}
.de{font:13px var(--mono);color:var(--t3);display:flex;gap:8px;align-items:baseline}.de s{text-decoration-thickness:1px}
.off{color:var(--ac2);font-weight:500}
.por{font:500 24px/1.1 var(--mono);font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.cupom{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--ac2);margin-top:2px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;margin-top:10px;background:var(--ac);color:#fff;text-decoration:none;font-weight:500;font-size:14px;border-radius:8px;height:36px;padding:0 14px;transition:background-color .15s var(--ease),transform .12s var(--ease)}
.btn:hover{background:var(--ac2)}.btn:active{transform:scale(.98)}
.btn2{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 14px;border-radius:8px;border:1px solid var(--line);background:var(--card);text-decoration:none;font-size:14px}
aside{position:sticky;top:120px;display:flex;flex-direction:column;gap:12px}
aside .box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;font-size:14px;color:var(--t2)}
.appbar{display:flex;align-items:center;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 12px 12px 16px;margin-bottom:24px}.appbar[hidden]{display:none}.appbar img{border-radius:10px;flex:none}.appbar p{margin:0;flex:1;font-size:13px;line-height:18px;color:var(--t2)}.appbar b{font-weight:500;color:var(--t1)}.appbar .btn{margin:0}.appbar .x{border:0;background:none;color:var(--t3);font-size:20px;width:32px;height:32px;border-radius:8px;cursor:pointer}.appbar .x:hover{background:var(--raised)}button.btn{border:0;cursor:pointer;font-family:var(--sans)}aside h3{margin:0 0 8px;font-size:15px;font-weight:500;color:var(--t1)}aside p{margin:0 0 12px}aside .box p:last-child{margin:0}
.social{display:flex;align-items:center;justify-content:space-between;height:40px;padding:0 12px;margin-top:8px;border-radius:8px;border:1px solid var(--line);text-decoration:none;color:var(--t1);font-weight:500;transition:background-color .15s var(--ease)}
.social:hover{background:var(--raised)}.social .dot{width:8px;height:8px;border-radius:50%;margin-right:10px}.social span{display:flex;align-items:center}
footer{border-top:1px solid var(--line)}footer div{max-width:1120px;margin:auto;padding:24px;font-size:13px;color:var(--t3)}footer p{margin:0 0 8px}
.review{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:32px}
.review h1{font-size:28px;line-height:1.2;font-weight:500;margin:12px 0 24px;letter-spacing:-.01em}
.vitrine{display:grid;grid-template-columns:1fr 240px;border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-bottom:24px}
.vitrine .img{background:#fff;padding:24px;display:flex;align-items:center;justify-content:center}.vitrine img{max-width:100%;height:260px;object-fit:contain}
.vitrine .canhoto{border-left:1.5px dashed rgba(31,27,22,.18)}
.review p{color:var(--t2);font-size:15px;line-height:24px}
.pc{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin:24px 0}.pc h3{font-size:15px;font-weight:500;margin:0 0 8px}.pc ul{padding-left:18px;margin:0;color:var(--t2)}.pc li{margin-bottom:4px}
.review .nota{font:12px/18px var(--mono);color:var(--t3);margin-top:16px}
.vazio{padding:48px 20px;text-align:center;color:var(--t2)}
@media(max-width:860px){main{grid-template-columns:minmax(0,1fr);padding:24px 16px 40px;gap:24px}aside{position:static}.top{padding:0 16px;gap:12px}.nichos{padding:0 16px 12px}
.oferta{grid-template-columns:96px 1fr}.corpo .meta span:nth-child(2){display:none}.foto img{width:72px;height:72px}.corpo{padding:12px 16px}
.canhoto{grid-column:1/-1;border-left:0;border-top:1.5px dashed rgba(31,27,22,.18);flex-direction:row;flex-wrap:wrap;align-items:center;column-gap:12px;padding:12px 16px}
.canhoto:before,.canhoto:after{display:none}.canhoto .btn{margin:0 0 0 auto}.por{font-size:20px}
.vitrine{grid-template-columns:1fr}.vitrine .canhoto{border-top:1.5px dashed rgba(31,27,22,.18)}.pc{grid-template-columns:1fr}.review{padding:20px}.review h1{font-size:22px}.logo b{display:none}}
"""


PWA_JS = """<script>
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js');
(function(){const box=document.getElementById('app');if(!box)return;
const inst=matchMedia('(display-mode: standalone)').matches||navigator.standalone;if(inst||localStorage.appx)return;document.getElementById('app-x').onclick=()=>{localStorage.appx=1;box.hidden=true};
const ios=/iphone|ipad|ipod/i.test(navigator.userAgent),btn=document.getElementById('app-btn'),txt=document.getElementById('app-txt');let ev=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();ev=e;box.hidden=false});
btn.onclick=async()=>{if(!ev)return;ev.prompt();await ev.userChoice;ev=null;box.hidden=true};
if(ios){box.hidden=false;btn.remove();txt.innerHTML='<b>Vale o Cupom no iPhone</b><br>No Safari, toque em Compartilhar e depois em Adicionar à Tela de Início'}})();
</script>"""

MANIFEST = {"name": "Vale o Cupom", "short_name": "Vale o Cupom", "description": "Ofertas com cupom, conferidas, em vários nichos",
            "start_url": "/?app=1", "scope": "/", "display": "standalone", "background_color": "#f7f4ee", "theme_color": "#1f1b16", "lang": "pt-BR",
            "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                      {"src": "/icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}

SW = """const C='vc-v1';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(['/','/icon-192.png'])))});
self.addEventListener('activate',e=>e.waitUntil(clients.claim()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
e.respondWith(fetch(r).then(res=>{const cp=res.clone();caches.open(C).then(c=>c.put(r,cp));return res}).catch(()=>caches.match(r).then(m=>m||caches.match('/'))))});
"""


def pagina(titulo, descricao, url, corpo, nicho_on="", busca=True, extra_head=""):
    nav = f'<a href="/" class="{"on" if not nicho_on else ""}">Todas</a>' + "".join(
        f'<a href="/{slug(n)}/" class="{"on" if n == nicho_on else ""}">{e(n)}</a>' for n in nichos_usados)
    caixa = f'<label class="busca">{I_SEARCH}<input id="busca" type="search" placeholder="Buscar" aria-label="Buscar ofertas"></label>' if busca else ''
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title><meta name="description" content="{e(descricao)}"><link rel="canonical" href="{SITE}{url}">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(descricao)}"><meta property="og:url" content="{SITE}{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#1f1b16"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><meta name="apple-mobile-web-app-title" content="Vale o Cupom">{FONTES}{extra_head}
<style>{CSS}</style></head><body>
<header><div class="top"><a class="logo" href="/">{TICKET}<b>Vale o Cupom</b></a>{caixa}</div>
<nav class="nichos" aria-label="Nichos">{nav}</nav></header>
{corpo}
<footer><div><p>Preços, estoque e cupons podem mudar a qualquer momento. Confira sempre na página da loja antes de comprar. Ofertas conferidas pela última vez em {e(atualizado)}.</p>
<p>Somos afiliados: quando você compra pelos nossos links, podemos receber uma comissão da loja, sem custo extra para você. <a href="/privacidade/">Política de privacidade</a></p></div></footer>{PWA_JS}
</body></html>"""


def slug(t):
    import re, unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def cupom_txt(p):
    c = (p.get("cupom") or "").strip()
    if not c:
        return ""
    return "Cupom no anúncio" if c.lower().startswith("ative") else "Cupom " + c


def dm(data):
    return (data or "")[:5]


def canhoto(p, botao):
    d = desconto(p)
    de = f'<div class="de"><s>{brl(p["antigo"])}</s><span class="off">−{d}%</span></div>' if d else ""
    cup = f'<span class="cupom">{I_TICKET}{e(cupom_txt(p))}</span>' if p.get("cupom") else ""
    return f'<div class="canhoto">{de}<div class="por">{brl(p["preco"])}</div>{cup}{botao}</div>'


def card(p):
    d = desconto(p)
    busca = e((p["titulo"] + " " + p.get("cat", "") + " " + p["nicho"]).lower())
    url = f"/oferta/{e(p['slug'])}/"
    botao = f'<a class="btn" href="{e(p["link"])}" target="_blank" rel="sponsored noopener">Pegar oferta{I_ARROW}</a>'
    return f"""<article class="oferta" data-b="{busca}" data-d="{d or 0}" data-c="{1 if p.get('cupom') else 0}" data-t="{p.get('criado', 0)}" data-dest="{1 if p.get('dest') else 0}">
<a class="foto" href="{url}"><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}" loading="lazy" width="88" height="88"></a>
<div class="corpo"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span class="conf">{I_CHECK}conferido {e(dm(p.get('data')))}</span></div>
<h2><a href="{url}">{e(p['titulo'])}</a></h2><a class="mais" href="{url}">Vale a pena?</a></div>
{canhoto(p, botao)}</article>"""


def lateral():
    s = ""
    if cfg.get("whats"):
        s += f'<a class="social" href="{e(cfg["whats"])}" target="_blank" rel="noopener"><span><i class="dot" style="background:#25a35a"></i>WhatsApp</span>{I_ARROW}</a>'
    if cfg.get("tele"):
        s += f'<a class="social" href="{e(cfg["tele"])}" target="_blank" rel="noopener"><span><i class="dot" style="background:#2a8bd6"></i>Telegram</span>{I_ARROW}</a>'
    return f"""<aside><div class="box"><h3>Receba as ofertas</h3><p>As melhores saem também nos nossos canais, várias vezes por dia.</p>{s}</div>
<div class="box"><h3>Como escolhemos</h3><p>Só entra oferta com cupom ou desconto real. Conferimos o anúncio antes de publicar e dizemos se vale a pena. O preço final é sempre o da loja.</p></div></aside>"""


JS = """<script>
const L=document.getElementById('lista'),q=document.getElementById('busca'),cs=[...L.querySelectorAll('.oferta')];
function f(){const t=(q.value||'').toLowerCase();let n=0;cs.forEach(c=>{const ok=c.dataset.b.includes(t)&&(!window.soCupom||c.dataset.c=='1');c.style.display=ok?'':'none';if(ok)n++});document.getElementById('vazio').style.display=n?'none':''}
q.addEventListener('input',f);
document.querySelectorAll('.abas button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.abas button').forEach(x=>{x.classList.remove('on');x.setAttribute('aria-pressed','false')});b.classList.add('on');b.setAttribute('aria-pressed','true');const k=b.dataset.k;window.soCupom=k=='c';
const ord={dest:(a,b)=>b.dataset.dest-a.dataset.dest,t:(a,b)=>b.dataset.t-a.dataset.t,d:(a,b)=>b.dataset.d-a.dataset.d,c:(a,b)=>b.dataset.d-a.dataset.d}[k];cs.sort(ord).forEach(c=>L.appendChild(c));f()});
</script>"""


def lista(ps, titulo, descricao, url, nicho=""):
    ncup = sum(1 for p in ps if p.get("cupom"))
    sub = f"{len(ps)} ofertas conferidas em {e(atualizado)}, {ncup} com cupom. O preço final é sempre o da loja"
    abas = '<div class="abas" role="group" aria-label="Ordenar"><button class="on" aria-pressed="true" data-k="dest">Destaques</button><button aria-pressed="false" data-k="t">Mais recentes</button><button aria-pressed="false" data-k="d">Maior desconto</button><button aria-pressed="false" data-k="c">Só com cupom</button></div>'
    corpo = f"""<main><section><div class="appbar" id="app" hidden><img src="/icon-192.png" alt="" width="40" height="40"><p id="app-txt"><b>Vale o Cupom no celular</b><br>Instale e abra as ofertas como um app</p><button class="btn" id="app-btn" type="button">Instalar</button><button class="x" id="app-x" type="button" aria-label="Fechar">×</button></div><div class="titulo"><h1>{e(titulo)}</h1><p>{sub}</p></div>{abas}<div id="lista">{''.join(card(p) for p in ps)}</div>
<p id="vazio" class="vazio" style="display:none">Nenhuma oferta com esse nome</p></section>{lateral()}</main>{JS}"""
    return pagina(f"{titulo} | {NOME}", descricao, url, corpo, nicho)


def review(p):
    li = lambda t: "".join(f"<li>{e(x)}</li>" for x in (t or "").split("\n") if x.strip())
    ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": p["titulo"], "image": p.get("img"),
                     "description": p.get("desc", ""), "offers": {"@type": "Offer", "price": round(p["preco"], 2),
                     "priceCurrency": "BRL", "url": p["link"], "availability": "https://schema.org/InStock"}}, ensure_ascii=False)
    botao = f'<a class="btn" href="{e(p["link"])}" target="_blank" rel="sponsored noopener">Ir para {e(p["loja"])}{I_ARROW}</a>'
    corpo = f"""<main><article class="review"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span class="conf">{I_CHECK}conferido {e(dm(p.get('data')))}</span></div>
<h1>{e(p['titulo'])}: vale a pena?</h1>
<div class="vitrine"><div class="img"><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}"></div>{canhoto(p, botao)}</div>
<p>{e(p.get('desc'))}</p><div class="pc"><div><h3>Pontos fortes</h3><ul>{li(p.get('pros'))}</ul></div><div><h3>Atenção</h3><ul>{li(p.get('contras'))}</ul></div></div>
<p class="nota">Preço visto em {e(p.get('data'))}. Pode mudar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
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
    for f in (BASE / "vale_static").iterdir():
        shutil.copy(f, OUT / f.name)
    (OUT / "manifest.webmanifest").write_text(json.dumps(MANIFEST, ensure_ascii=False), encoding="utf-8")
    (OUT / "sw.js").write_text(SW, encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (OUT / "404.html").write_text(pagina(f"Página não encontrada | {NOME}", "", "/404", '<main><section class="vazio"><h1 style="font-weight:500">Essa oferta saiu do ar</h1><p><a class="btn" href="/">Ver ofertas de hoje</a></p></section></main>', busca=False), encoding="utf-8")
    print(f"vale/: {len(produtos)} ofertas, {len(urls)} páginas")


if __name__ == "__main__":
    main()
