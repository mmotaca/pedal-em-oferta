"""Gera o site Vale o Cupom (pasta vale/) a partir de ofertas.json.
O Cloudflare Pages roda: python3 gerar_vale.py  (pasta de saída: vale)
Cada oferta pode ter "nicho" e "loja"; sem isso, entra em "Esporte e ciclismo" / "Mercado Livre"."""
import hashlib
import html
import json
import re
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from postar import brl, desconto, ordenar

BASE = Path(__file__).resolve().parent
OUT = BASE / "vale"
SITE = "https://valeocupom.com.br"
NOME = "Vale o Cupom"
SLOGAN = "Ofertas conferidas, com cupom, em vários nichos"
NICHOS = ["Esporte e ciclismo", "Calçados e roupas", "Casa", "Ferramentas", "Eletrônicos", "Beleza", "Bebês e brinquedos"]

db = json.loads((BASE / "ofertas.json").read_text(encoding="utf-8"))
cfg = db.get("cfg", {})
produtos = ordenar([p for p in db["produtos"] if p.get("link") and p.get("titulo") and p.get("ativo", True)])
encerrados = [p for p in db["produtos"] if p.get("link") and p.get("titulo") and p.get("slug") and not p.get("ativo", True)]
for p in produtos + encerrados:
    p.setdefault("nicho", "Esporte e ciclismo")
    p.setdefault("loja", "Mercado Livre")
# Amazon: a regra do Associados só deixa mostrar preço e foto vindos da API (Creators API, liberada com
# 10 vendas em 30 dias). Até lá as ofertas da Amazon entram SEM preço e SEM foto (campo "preco" vazio).
# Elas ficam fora de "produtos" para não entrar em contas de preço/desconto/guias.
sem_preco = [p for p in produtos if not p.get("preco")]
produtos = [p for p in produtos if p.get("preco")]
encerrados = [p for p in encerrados if p.get("preco")]

# Vitrine (pedido do Marcelo em 18/12): abrir o site com itens baratos (até R$ 400), de marca famosa
# ou com "ganhos extras" (suplementos, beleza...), sem várias ofertas da mesma categoria em sequência.
MARCAS = ("nike", "adidas", "puma", "olympikus", "mizuno", "asics", "lego", "mattel", "hasbro", "hot wheels", "principia",
          "kérastase", "kerastase", "armani", "ralph lauren", "boticário", "natura", "epidrat", "la roche", "cerave", "loreal",
          "l'oréal", "wella", "soldiers", "black skull", "growth", "max titanium", "integralmedica", "ftw", "bodybuilders",
          "arno", "mondial", "britânia", "philco", "electrolux", "brastemp", "consul", "samsung", "lg", "bestway", "intex",
          "shimano", "caloi", "oggi", "specialized", "garmin", "xiaomi", "jbl", "stanley")


def _vitrine_chave(p):
    t = p["titulo"].lower()
    forte = (p.get("origem") or "").startswith(("ganhos extras", "marca")) or any(m in t for m in MARCAS)
    preco = p.get("preco") or 0
    faixa_ = 0 if preco <= 150 else 1 if preco <= 400 else 2 if preco <= 1000 else 3
    return (faixa_ >= 2, 0 if forte else 1 if p.get("cupom") else 2, faixa_, -desconto(p))


def vitrine(ps):
    fila, out = sorted(ps, key=_vitrine_chave), []
    while fila:
        ult = [q.get("cat") or q["nicho"] for q in out[-3:]]
        i = next((k for k, q in enumerate(fila[:8]) if (q.get("cat") or q["nicho"]) not in ult), 0)
        out.append(fila.pop(i))
    for n, q in enumerate(out):
        q["_ordem"] = len(out) - n
    return out


produtos = vitrine(produtos)


def acertar_textos(p):
    """O texto da oferta é escrito uma vez, mas o preço muda na revisão diária. Aqui o "40% mais barato" e o
    "por menos de R$ 35" do texto passam a bater com o preço de hoje (página que se contradiz perde venda e Google)."""
    pct = desconto(p)

    def trecho(t):
        t = re.sub(r"\b\d+%(?= mais barat| de desconto| abaixo d)", f"{pct}%", t)
        t = re.sub(r"\b([Dd]esconto(?: pequeno,)? de )\d+%", rf"\g<1>{pct}%", t)
        teto = re.search(r"por menos de R\$ (\d+(?:\.\d{3})*(?:,\d\d)?)(?! cada|[\d,.]*\d)", t)
        if teto and p["preco"] >= float(teto[1].replace(".", "").replace(",", ".")):
            t = t.replace(teto[0], f"por {brl(p['preco'])}")
        return t
    for campo in ("desc", "pros", "contras"):
        linhas = (p.get(campo) or "").split("\n")
        if not pct:  # sem preço anterior não há porcentagem a citar
            linhas = [x for x in linhas if not re.search(r"\d+%(?= mais barat| de desconto| abaixo d)|[Dd]esconto(?: pequeno,)? de \d+%", x)]
        p[campo] = "\n".join(trecho(x) for x in linhas)


for _p in produtos:
    acertar_textos(_p)
AMAZON_TAG = "valeocupom-20"
AMAZON_VITRINES = [("Ofertas do Dia da Amazon", "Descontos relâmpago e ofertas do dia", "https://www.amazon.com.br/deals"),
                   ("Mais vendidos em Esportes", "Ranking da Amazon, atualizado a cada hora", "https://www.amazon.com.br/gp/bestsellers/sports"),
                   ("Mais vendidos em Beleza", "Ranking da Amazon, atualizado a cada hora", "https://www.amazon.com.br/gp/bestsellers/beauty"),
                   ("Mais vendidos em Moda", "Tênis, roupas e acessórios", "https://www.amazon.com.br/gp/bestsellers/fashion")]
e = lambda s: html.escape(str(s or ""), quote=True)
# O site informa datas de Brasília; ordenar DD/MM/AAAA como texto dá erro na virada do mês.
HOJE_BR = datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def data_conferencia(p):
    """Data documentada de conferência, sem inventar a data de hoje se faltar."""
    try:
        return datetime.strptime(p.get("data") or "", "%d/%m/%Y").date()
    except (TypeError, ValueError):
        return None


def ultima_conferencia(ps):
    datas = [d for p in ps if (d := data_conferencia(p)) is not None]
    return max(datas).strftime("%d/%m/%Y") if datas else ""


atualizado = ultima_conferencia(produtos)
INSTA = cfg.get("insta") or "https://www.instagram.com/valeocupom/"
TIKTOK = cfg.get("tiktok") or "https://www.tiktok.com/@valeocupom"
nichos_usados = [n for n in NICHOS if any(p["nicho"] == n for p in produtos + sem_preco)]

# Logo (23/12/2026, escolha do Marcelo): recibo saindo da impressora com o % impresso e o risco vermelho.
TICKET = ('<svg viewBox="0 0 64 64" width="28" height="28" aria-hidden="true"><g transform="rotate(-6 32 32)">'
          '<path d="M15 10H49V50l-3 4-3-4-3 4-3-4-3 4-3-4-3 4-3-4-3 4-3-4-3 4-2-2.7Z" fill="#fffdf6" stroke="#111" stroke-width="3.6" stroke-linejoin="round"/>'
          '<rect x="9" y="6.5" width="46" height="7" rx="3.5" fill="#111"/><path d="M21 20.5h22" stroke="#111" stroke-width="2.6" stroke-dasharray="3 2.2"/>'
          '<circle cx="25.5" cy="30" r="3.6" fill="#111"/><circle cx="38.5" cy="42" r="3.6" fill="#111"/>'
          '<path d="M40 26.5 24 45.5" stroke="#d7261e" stroke-width="4.6" stroke-linecap="round"/></g></svg>')
# Ícones lucide (16px, traço 1.5)
I_TICKET = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 9a3 3 0 0 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 0 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/><path d="M13 5v2M13 17v2M13 11v2"/></svg>'
I_CHECK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>'
I_ARROW = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7h10v10M7 17 17 7"/></svg>'
I_PHONE = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="2"/><path d="M11 18h2"/></svg>'
I_TRUCK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.62l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>'
I_SEARCH = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>'
# Travelpayouts Drive (afiliado de viagens do Marcelo). Tirado em 24/12 (PR 25) e recolocado em 28/12 a pedido do suporte deles, para testar.
TRAVELPAYOUTS = '''<script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
  (function () {
      var script = document.createElement("script");
      script.async = 1;
      script.setAttribute("data-cmp-ab","2");
      script.src = 'https://emrldtp.cc/NjE5Mjc3.js?t=619277';
      document.head.appendChild(script);
  })();
</script>'''
# Fonte servida pelo próprio site (vale_static/): Archivo (Omnibus-Type, licença OFL), variável em peso (400 a 700) e
# largura (70 a 100), subconjunto latin. A largura estreita é a dos preços, com cara de etiqueta de encarte.
# Um arquivo só (~48 KB) no lugar das 3 fontes antigas (~60 KB). Se trocar o arquivo, mude o nome (o cache é de 1 ano).
# preconnect ao http2.mlstatic.com: as fotos das ofertas vêm de lá.
FONTES = ('<link rel="preload" href="/font-archivo-v1.woff2" as="font" type="font/woff2" crossorigin>'
          '<link rel="preconnect" href="https://http2.mlstatic.com">')
_LATIN = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
FONT_FACE = (f"@font-face{{font-family:'Archivo';font-style:normal;font-weight:400 700;font-stretch:70% 100%;font-display:swap;"
             f"src:url(/font-archivo-v1.woff2) format('woff2');unicode-range:{_LATIN}}}"
             # IBM Plex Mono (OFL), só para as linhas de "nota fiscal" (~14 KB)
             f"@font-face{{font-family:'Nota';font-style:normal;font-weight:500;font-display:swap;src:url(/font-mono-v1.woff2) format('woff2');unicode-range:{_LATIN}}}")

CSS = """
:root{--bg:#f3f3f1;--card:#fff;--raised:#ebebe8;--line:rgba(20,20,20,.08);--t1:#141414;--t2:#4f4f4f;--t3:#6b6b6b;
--ac:#c2410c;--ac2:#a8380a;--ink:#141414;--ok:#1f7a4d;--sans:'Archivo',system-ui,sans-serif;--mono:'Archivo',system-ui,sans-serif;--ease:cubic-bezier(.22,1,.36,1)}
*{box-sizing:border-box}body{margin:0;font:15px/22px var(--sans);background:var(--bg);color:var(--t1);-webkit-font-smoothing:antialiased}
a{color:inherit}.ic{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;flex:none}
header{background:var(--ink);color:#f2f2f0;position:sticky;top:0;z-index:5}
.top{max-width:1120px;margin:auto;display:flex;gap:24px;align-items:center;padding:0 24px;height:60px}
.logo{display:flex;gap:8px;align-items:center;text-decoration:none;font-weight:600;font-size:17px;white-space:nowrap}
.busca{flex:1;max-width:440px;margin-left:auto;display:flex;align-items:center;gap:8px;background:#262626;border-radius:8px;padding:0 12px;height:36px;color:#a8a8a8}
#busca{flex:1;min-width:0;background:none;border:0;color:#f2f2f0;font:14px var(--sans);outline:none}#busca::placeholder{color:#8a8a8a}
.busca:focus-within{box-shadow:0 0 0 2px #c2410c}
.nichos{max-width:1120px;margin:auto;display:flex;gap:4px;overflow-x:auto;padding:0 24px 12px;scrollbar-width:none}
.nichos a{flex:none;border-radius:6px;padding:4px 10px;font-size:14px;text-decoration:none;color:#a8a8a8;transition:color .15s var(--ease),background-color .15s var(--ease)}
.nichos a:hover{color:#f2f2f0}.nichos a.on{background:#262626;color:#f2f2f0}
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
.conf{display:inline-flex;align-items:center;gap:4px;color:#1f7a4d}.conf .ic{width:12px;height:12px;stroke-width:2}
.oferta h2{font-size:16px;line-height:22px;font-weight:500;margin:8px 0 0}.oferta h2 a{text-decoration:none}.oferta h2 a:hover{color:var(--ac2)}
.mais{display:inline-block;margin-top:8px;font-size:13px;color:var(--t2);text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px}.mais:hover{color:var(--t1)}
.canhoto{position:relative;border-left:1.5px dashed rgba(20,20,20,.18);padding:16px 20px;display:flex;flex-direction:column;justify-content:center;gap:4px;background:var(--card)}
.canhoto:before,.canhoto:after{content:"";position:absolute;left:-9px;width:16px;height:16px;border-radius:50%;background:var(--bg);border:1px solid var(--line)}
.canhoto:before{top:-9px}.canhoto:after{bottom:-9px}
.de{font:13px var(--mono);color:var(--t3);display:flex;gap:8px;align-items:baseline}.de s{text-decoration-thickness:1px}
.off{color:var(--ac2);font-weight:500}
.sem-foto{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;width:100%;height:100%;min-height:88px;color:var(--t3);text-align:center}.sem-foto small{font-size:11px;line-height:14px;text-decoration:none}.foto:has(.sem-foto){text-decoration:none}.sp-por{font:500 15px/1.3 var(--sans)!important;color:var(--t2)}
.por{font:500 24px/1.1 var(--mono);font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.cupom{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--ac2);margin-top:2px}
.links{max-width:480px;margin:0 auto;padding:32px 16px 48px}.lk-topo{text-align:center;margin-bottom:24px}.lk-topo svg{width:44px;height:44px}.lk-topo h1{font-size:24px;font-weight:500;margin:8px 0 4px}.lk-topo p{color:var(--t2);margin:0}.links h2{font-size:15px;font-weight:500;color:var(--t2);margin:28px 0 10px}.lk-lista{display:flex;flex-direction:column;gap:8px}.lk{display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;color:var(--t1);text-decoration:none;transition:background-color .15s var(--ease)}.lk:hover{background:var(--raised)}.lk span{display:flex;flex-direction:column;gap:2px;min-width:0}.lk b{font-weight:500;font-size:15px}.lk small{color:var(--ac2);font-family:var(--mono);font-size:12px}.lk-lista:first-of-type .lk small{color:var(--t3);font-family:var(--sans)}.lk-nota{color:var(--t3);font-size:12px;line-height:18px;margin-top:24px;text-align:center}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;margin-top:10px;background:var(--ac);color:#fff;text-decoration:none;font-weight:500;font-size:14px;border-radius:8px;height:36px;padding:0 14px;transition:background-color .15s var(--ease),transform .12s var(--ease)}
.btn:hover{background:var(--ac2)}.btn:active{transform:scale(.98)}
.btn2{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 14px;border-radius:8px;border:1px solid var(--line);background:var(--card);text-decoration:none;font-size:14px}
aside{position:sticky;top:120px;display:flex;flex-direction:column;gap:12px}
aside .box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;font-size:14px;color:var(--t2)}
.appbar{display:flex;align-items:center;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 12px 12px 16px;margin-bottom:24px}.appbar[hidden]{display:none}.appbar img{border-radius:10px;flex:none}.appbar p{margin:0;flex:1;font-size:13px;line-height:18px;color:var(--t2)}.appbar b{font-weight:500;color:var(--t1)}.appbar .btn{margin:0}.appbar .x{border:0;background:none;color:var(--t3);font-size:20px;width:32px;height:32px;border-radius:8px;cursor:pointer}.appbar .x:hover{background:var(--raised)}button.btn{border:0;cursor:pointer;font-family:var(--sans)}aside h3,aside .box-t{margin:0 0 8px;font-size:15px;font-weight:500;color:var(--t1)}aside p{margin:0 0 12px}aside .box p:last-child{margin:0}
.social{display:flex;align-items:center;justify-content:space-between;height:40px;padding:0 12px;margin-top:8px;border-radius:8px;border:1px solid var(--line);text-decoration:none;color:var(--t1);font-weight:500;transition:background-color .15s var(--ease)}
.social:hover{background:var(--raised)}.social .dot{width:8px;height:8px;border-radius:50%;margin-right:10px}.social span{display:flex;align-items:center}
footer{border-top:1px solid var(--line)}footer div{max-width:1120px;margin:auto;padding:24px;font-size:13px;color:var(--t3)}footer p{margin:0 0 8px}
.review{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:32px}
.review h1{font-size:28px;line-height:1.2;font-weight:500;margin:12px 0 24px;letter-spacing:-.01em}
.vitrine{display:grid;grid-template-columns:1fr 240px;border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-bottom:24px}
.vitrine .img{background:#fff;padding:24px;display:flex;align-items:center;justify-content:center}.vitrine img{max-width:100%;height:260px;object-fit:contain}
.vitrine .canhoto{border-left:1.5px dashed rgba(20,20,20,.18)}
.review p{color:var(--t2);font-size:15px;line-height:24px}
.video{margin:24px 0}.yt{display:block;position:relative;width:100%;aspect-ratio:16/9;border:0;background:#141414;overflow:hidden}.yt img{width:100%;height:100%;object-fit:cover;display:block}.yt .play{position:absolute;inset:0;margin:auto;width:64px;height:64px;border-radius:50%;background:var(--ink);color:var(--y);display:flex;align-items:center;justify-content:center}.yt:focus-visible{outline:3px solid var(--ac);outline-offset:2px}
.pc{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin:24px 0}h2.h3{font-size:1.17em;margin:1em 0}.pc h3,.pc h2{font-size:15px;font-weight:500;margin:0 0 8px}.pc ul{padding-left:18px;margin:0;color:var(--t2)}.pc li{margin-bottom:4px}
.parec{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}.parec a{display:flex;flex-direction:column;gap:4px;color:inherit;text-decoration:none;font-size:14px;line-height:20px}.parec img,.escolha img{width:100%;height:130px;object-fit:contain;background:#fff;border-radius:8px}.parec small{color:var(--t3)}.parec a:hover span{text-decoration:underline}
.escolha{display:grid;grid-template-columns:180px 1fr;gap:20px;align-items:center;margin:12px 0}.escolha img{height:160px}.escolha p{margin:0 0 12px}.escolha .val{font-size:24px;font-weight:600;color:var(--t1,inherit);margin:0 0 4px}
@media(max-width:640px){.parec{grid-template-columns:1fr 1fr}.escolha{grid-template-columns:120px 1fr;gap:14px}.escolha img{height:120px}.tab table{min-width:0!important;font-size:13px!important}.tab th:nth-child(5),.tab td:nth-child(5){display:none}.tab th,.tab td{padding-right:8px!important}}
.tab{overflow-x:auto;margin:16px 0 8px}.tab table{border-collapse:collapse;width:100%;min-width:560px;font-size:14px}.tab th,.tab td{text-align:left;padding:10px 12px 10px 0;border-top:1px solid var(--line);vertical-align:top}.tab th{border:0;font-weight:500;color:var(--t3)}.tab td:nth-child(2){white-space:nowrap}
.g-lista{list-style:none;padding:0;margin:24px 0}.g-lista li{border-top:1px solid var(--line);padding:20px 0}.g-lista h2{font-size:18px;font-weight:500;margin:0 0 4px}.g-lista h2 a{color:inherit;text-decoration:none}.g-preco{font:13px/20px var(--mono)!important;color:var(--t3)!important;margin:0 0 8px}.g-lista h3{font-size:16px;font-weight:500;margin:0 0 4px}.g-lista h3 a{color:inherit;text-decoration:none}.g-lista li p{margin:0 0 8px}.g-lista li p:last-child{margin:0}.g-rev{margin-left:12px;font-size:14px;color:var(--t2)}.g-faq{font-size:20px;font-weight:500;margin:32px 0 8px}.guia h3{font-size:16px;font-weight:500;margin:20px 0 4px}
.conta{margin:24px 0;padding:20px;background:#fff;border:2px solid var(--ink);border-radius:12px}.conta-t{font:13px/18px var(--mono)!important;color:var(--t3)!important;margin:0 0 12px;padding-bottom:12px;border-bottom:1.5px dashed rgba(17,17,17,.3)}
.conta dl{margin:0}.conta dl div{display:grid;grid-template-columns:1fr auto;gap:2px 16px;align-items:baseline;padding:10px 0}.conta dt{font-weight:600;font-size:17px;line-height:24px}.conta dt small{display:block;font:12px/18px var(--mono);color:var(--t3)}.conta dd{margin:0;font-weight:700;font-stretch:78%;font-size:34px;line-height:38px;text-align:right;white-space:nowrap}
.conta dl .cf{align-items:center}.conta .cf dt{position:relative;min-height:80px;padding-left:80px;display:flex;flex-direction:column;justify-content:center}.conta .cf img{position:absolute;left:0;top:0;width:64px;height:80px;object-fit:contain}
.conta .pe{margin:8px 0 0;padding-top:12px;border-top:1.5px dashed rgba(17,17,17,.3)}
.calc{margin:16px 0 24px}.calc-c{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:0 0 20px}.calc label{display:block;font-size:14px;line-height:20px;font-weight:500}.calc-c input[type=text]{width:100%;box-sizing:border-box;margin-top:6px;height:44px;border:2px solid var(--ink);border-radius:10px;padding:0 12px;font:500 18px var(--mono);background:#fff;color:var(--ink)}.calc input[type=range]{width:100%;height:44px;margin-top:6px;accent-color:var(--ink)}
.calc ul{list-style:none;margin:0;padding:0}.calc li{padding:10px 0;border-top:1px solid var(--line)}.calc li p{display:flex;justify-content:space-between;gap:12px;margin:0 0 6px;font-size:14px;line-height:20px;color:var(--t1)}.calc li b{white-space:nowrap;text-align:right}.calc li b small{display:block;font-weight:400;font-size:12px;line-height:16px;color:var(--t3)}
.cbar{display:block;position:relative;height:18px;border-radius:4px;background:rgba(17,17,17,.06);overflow:hidden}.cbar i{position:absolute;left:0;top:0;bottom:0;border-radius:4px 0 0 4px}.cbar .m{background:repeating-linear-gradient(135deg,rgba(215,38,30,.5) 0 3px,transparent 3px 7px)}.cbar .g{background:#d7261e}.vento .cbar .g{background:#111}
.leg{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;line-height:18px;color:var(--t2);margin:0 0 8px}.leg span{display:flex;align-items:center;gap:6px}.leg i{position:static;display:inline-block;width:18px;height:12px;border-radius:3px}.leg .m{background:repeating-linear-gradient(135deg,rgba(215,38,30,.5) 0 3px,transparent 3px 7px)}.leg .g{background:#d7261e}.leg .v{background:#111}
.guia-l{padding-left:20px;margin:0 0 8px;color:var(--t2);font-size:15px;line-height:24px}.guia-l li{margin-bottom:6px}.guia-l a{color:inherit}.escolha .gas{font:13px/18px var(--mono);color:var(--t3);margin:-6px 0 10px}
.calc-c select{width:100%;box-sizing:border-box;margin-top:6px;height:44px;border:2px solid var(--ink);border-radius:10px;padding:0 12px;font:500 18px var(--mono);background:#fff;color:var(--ink)}.p-res{font-weight:600;font-size:17px;line-height:24px;color:var(--t1);margin:0 0 12px}.calc .p-bar{display:flex;height:28px;border-radius:6px;overflow:hidden;background:rgba(17,17,17,.06);margin-bottom:12px}.p-bar i{display:block;height:100%}.p-bar .k,.p-leg .k{background:#111}.p-bar .a,.p-leg .a{background:#8a8a84}.p-bar .s,.p-leg .s{background:#d7261e}
@media(max-width:480px){.calc-c{grid-template-columns:1fr}.conta{padding:16px}.conta dd{font-size:28px}.conta .cf dt{padding-left:58px;min-height:64px}.conta .cf img{width:48px;height:64px}}
.cont{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:20px 0}.cont div{border:1px solid var(--line);border-radius:12px;padding:12px}.cont b{display:block;font:500 22px/28px var(--mono);color:var(--ac2)}.cont span{font-size:12px;color:var(--t3)}
.cps{list-style:none;padding:0;margin:8px 0 0}.cp{display:grid;grid-template-columns:88px minmax(0,1fr) auto;gap:16px;align-items:center;border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin-bottom:8px}.cp-esq{border-right:1.5px dashed rgba(20,20,20,.18);padding-right:12px;text-align:center}.cp-val{display:block;font:600 17px/22px var(--sans);color:var(--ac2)}.cp-tipo{font:11px var(--mono);color:var(--t3);letter-spacing:.04em}.cp h3{font-size:15px;font-weight:500;margin:0 0 2px}.cp h3 a{color:inherit;text-decoration:none}.cp-regra{font-size:13px!important;line-height:18px!important;margin:0}.passos{padding-left:20px;color:var(--t2);line-height:26px}.rel a{display:inline-block;margin:0 12px 8px 0;font-size:14px;color:var(--t2)}
@media(max-width:600px){.cont{grid-template-columns:repeat(2,1fr)}.cp{grid-template-columns:72px minmax(0,1fr)}.cp .btn{grid-column:1/-1;justify-content:center}}
.ring{border-radius:50%;padding:2.5px;flex:none;display:grid}.ring .av{box-shadow:0 0 0 2px var(--card)}.ring-ig{background:linear-gradient(45deg,#FEDA75,#FA7E1E 30%,#D62976 58%,#962FBF 80%,#4F5BD5)}.ring-tg{background:#26A5E4}
.btn-ig,.btn-tg{gap:6px;color:#fff;transition:filter .15s var(--ease)}.btn-ig{background:#0074cc}.btn-tg{background:#1d75b0}.btn-ig:hover{background:#0062ad}.btn-tg:hover{background:#17679c}.rc-btn{margin-top:0}.btn-ig .lg{border-radius:5px;box-shadow:0 0 0 1px rgba(255,255,255,.6)}.btn-tg .lg circle{fill:#fff}.btn-tg .lg path{fill:#1d75b0}
.lg{flex:none;display:block}.kicker{display:flex;align-items:center;gap:10px}.kl{display:inline-flex;gap:6px}.kl .lg{width:24px;height:24px}
.bolha-btn{color:#1d75b0!important}.rc-tg .chat{background:#dfe9d3}.rc-tg .chat-dia{background:rgba(255,255,255,.7)}
.canais{display:flex;gap:16px;align-items:center}.canais a{display:inline-flex;align-items:center;gap:6px;font-size:14px;color:var(--t2);text-decoration:none;transition:color .15s var(--ease)}.canais a:hover{color:var(--t1)}
.redes{margin-top:48px;padding:32px;border-radius:20px;background:var(--ink);color:#f2f2f0;display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,2fr);gap:32px;align-items:center}
.kicker{font:12px var(--mono);color:#ffb38a}.redes h2{font-size:28px;line-height:1.15;font-weight:500;margin:8px 0 12px;letter-spacing:-.01em}.redes-txt p{color:#a8a8a8;margin:0;font-size:15px;line-height:24px}
.redes-cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:stretch}.redes-cards .rc{display:flex;flex-direction:column}.redes-cards .ig-g{flex:1;min-height:0}.redes-cards .chat{flex:1}.redes-cards .ig-dest .ig-t{aspect-ratio:auto}.redes-cards .ig-dest .ig-t img{object-fit:contain}.redes-cards .ig-g{background:#e9e9e6;gap:6px;padding:6px}.redes-cards .ig-t{background:none}
.rc{background:var(--card);color:var(--t1);border-radius:16px;padding:16px;border:1px solid var(--line)}
.rc-head{display:flex;align-items:center;gap:12px}.av{width:40px;height:40px;border-radius:50%;background:var(--ink);display:grid;place-items:center;flex:none;box-shadow:0 0 0 2px var(--card),0 0 0 3.5px var(--ac)}
.rc-id{flex:1;min-width:0;display:flex;flex-direction:column}.rc-id b{font-weight:500;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rc-id span{display:inline-flex;align-items:center;gap:6px;font:12px var(--mono);color:var(--t3)}.rc-id .ic{width:14px;height:14px}
.rc-btn{height:32px;padding:0 14px;font-size:13px}.rc-bio{font-size:13px!important;line-height:20px!important;color:var(--t2);margin:12px 0!important}
.ig-g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;border-radius:10px;overflow:hidden}.ig-t{display:block;aspect-ratio:4/5;background:var(--raised)}.ig-t img{width:100%;height:100%;object-fit:cover;display:block;transition:opacity .15s var(--ease)}.ig-t:hover img{opacity:.85}
.rc-mini{margin-bottom:16px}.ig-dest{grid-template-columns:2fr 1fr;grid-template-rows:1fr 1fr}.ig-dest .ig-t:first-child{grid-row:1/3}.ig-dest .ig-t:not(:first-child){aspect-ratio:auto}.rc-mini .ig-g{margin-top:12px}.redes-cards .ig-g{margin-top:12px}.redes-cards .rc-bio{margin-bottom:0!important}
.chat{margin-top:12px;background:var(--raised);border-radius:12px;padding:12px;display:flex;flex-direction:column;align-items:flex-start;gap:8px}
.chat-dia{align-self:center;font:11px var(--mono);color:var(--t3);background:var(--card);border-radius:10px;padding:2px 10px}
.bolha{background:var(--card);border-radius:12px 12px 12px 4px;padding:8px;max-width:92%;box-shadow:0 1px 1px rgba(20,20,20,.06);font-size:13px;line-height:19px}.bolha img{width:100%;height:120px;object-fit:contain;background:#fff;border-radius:8px;display:block;margin-bottom:6px}
.bolha p{margin:0 0 4px!important;color:var(--t1)!important;font-size:13px!important;line-height:19px!important}.bolha s{color:var(--t3)}.bolha-btn{display:block;margin-top:6px;text-align:center;border-top:1px solid var(--line);padding-top:6px;color:#2a8bd6;font-weight:500}
@media(max-width:860px){.redes{grid-template-columns:1fr;padding:24px 16px;gap:20px}.redes h2{font-size:24px}}
@media(max-width:600px){.redes-cards{grid-template-columns:1fr}}
.review .nota{font:12px/18px var(--mono);color:var(--t3);margin-top:16px}
.vazio{padding:48px 20px;text-align:center;color:var(--t2)}
@media(max-width:860px){main{grid-template-columns:minmax(0,1fr);padding:24px 16px 40px;gap:24px}aside{position:static}.top{padding:0 16px;gap:12px}.nichos{padding:0 16px 12px}
.oferta{grid-template-columns:96px 1fr}.corpo .meta span:nth-child(2){display:none}.foto img{width:72px;height:72px}.corpo{padding:12px 16px}
.canhoto{grid-column:1/-1;border-left:0;border-top:1.5px dashed rgba(20,20,20,.18);flex-direction:row;flex-wrap:wrap;align-items:center;column-gap:12px;padding:12px 16px}
.canhoto:before,.canhoto:after{display:none}.canhoto .btn{margin:0 0 0 auto}.por{font-size:20px}
.vitrine{grid-template-columns:1fr}.vitrine .canhoto{border-top:1.5px dashed rgba(20,20,20,.18)}.pc{grid-template-columns:1fr}.review{padding:20px}.review h1{font-size:22px}.logo b{display:none}}
.hdr-app{margin-left:auto;display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 12px;border-radius:8px;color:#f2f2f0;text-decoration:none;font-size:14px;border:1px solid rgba(239,233,222,.14);white-space:nowrap;transition:background-color .15s var(--ease)}.hdr-app:hover{background:#262626}
main.cheia{grid-template-columns:minmax(0,1fr)}
.titulo{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap}
.canal{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);text-decoration:none;font-size:14px;transition:background-color .15s var(--ease)}.canal:hover{background:var(--raised)}.canais{display:flex;gap:8px;flex-wrap:wrap}.canal .dot{width:8px;height:8px;border-radius:50%;background:#2a8bd6}
.filtros{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:20px 0 16px;padding:8px;background:var(--raised);border-radius:12px}
.filtros select{height:36px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--t1);font:14px var(--sans);padding:0 32px 0 12px;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%236b6b6b' stroke-width='1.5' viewBox='0 0 24 24'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 10px center;cursor:pointer}
.chk{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);font-size:14px;cursor:pointer;user-select:none}
.chk input{position:absolute;opacity:0;pointer-events:none}.chk:has(input:checked){border-color:var(--ac);color:var(--ac2);background:#fbece4}.chk:has(input:focus-visible){outline:2px solid var(--ac);outline-offset:2px}
.filtros .n{margin-left:auto;font:12px var(--mono);color:var(--t3);padding:0 4px}
.busca+.hdr-app{margin-left:0}#lista.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(232px,1fr));gap:16px}
.grade .oferta{display:flex;flex-direction:column;grid-template-columns:none}.grade .oferta[hidden]{display:none}
.grade .foto{border-right:0;border-bottom:1px solid var(--line);padding:16px;aspect-ratio:1/1}.grade .foto img{width:100%;height:100%;max-height:200px}
.grade .corpo{padding:14px 16px 12px;flex:1}.grade .meta{justify-content:space-between}
.grade h2{font-size:15px;line-height:21px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:6px}
.grade .canhoto{border-left:0;border-top:1.5px dashed rgba(20,20,20,.18);padding:14px 16px 16px;justify-content:flex-start}
.grade .canhoto:before,.grade .canhoto:after{top:-9px;bottom:auto}.grade .canhoto:before{left:-9px}.grade .canhoto:after{left:auto;right:-9px}
.grade .de{min-height:18px}.tags{display:flex;flex-wrap:wrap;gap:4px 12px;min-height:20px}
.frete{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:#1f7a4d;margin-top:2px}
.grade .btn{width:100%}
.passos{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:24px}
.so{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px}.so.voce{border-color:var(--ac)}
.so h2{display:flex;align-items:center;gap:8px;font-size:18px;font-weight:500;margin:0 0 4px}.so .sub{margin:0 0 20px;color:var(--t2);font-size:14px}
.so .tag{font:12px var(--mono);color:var(--ac2);margin-left:auto}
.so ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:16px}.so li{display:grid;grid-template-columns:28px 1fr 132px;gap:12px;align-items:center}
.so .num{width:28px;height:28px;border-radius:50%;background:var(--raised);font:500 13px var(--mono);display:flex;align-items:center;justify-content:center}
.so li p{margin:0;font-size:14px;line-height:20px;color:var(--t2)}.so li b{font-weight:500;color:var(--t1)}
.tela{width:132px;height:96px;border-radius:12px;border:1px solid var(--line);background:#fff;position:relative;overflow:hidden;font:10px/12px var(--sans);color:var(--t2)}
.tela .barra{height:20px;background:var(--raised);display:flex;align-items:center;gap:4px;padding:0 6px}.tela .url{flex:1;height:10px;border-radius:5px;background:#fff}
.tela .alvo{position:absolute;display:flex;align-items:center;gap:4px;padding:4px 6px;border-radius:6px;background:var(--card);border:1.5px solid var(--ac);color:var(--t1);box-shadow:0 4px 12px rgba(0,0,0,.08);white-space:nowrap}
.tela .alvo .ic{width:12px;height:12px}.tela .lin{height:6px;border-radius:3px;background:var(--raised);margin:8px 8px 0}
.tela .icone{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);display:flex;flex-direction:column;align-items:center;gap:4px}.tela .icone img{border-radius:9px}
.appinst{margin-top:24px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
@media(max-width:860px){.hdr-app span{display:none}.hdr-app{padding:0 10px}#lista.grade{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.grade .foto{padding:10px}.grade .corpo{padding:10px 12px 8px}.grade .canhoto{flex-direction:column;align-items:stretch;padding:10px 12px 12px;border-top:1.5px dashed rgba(20,20,20,.18);gap:2px}
.grade .canhoto .btn{margin:8px 0 0}.grade .meta .conf{display:none}.grade h2{font-size:14px;line-height:19px}.grade .por{font-size:18px}.grade .cupom,.frete{font-size:12px}
.filtros{gap:6px}.filtros select{flex:1 1 140px}.filtros .n{width:100%;order:9;margin:0}.passos{grid-template-columns:1fr}.so li{grid-template-columns:28px 1fr}.so .tela{grid-column:2;width:100%;max-width:220px}}

.app .hero{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:48px;align-items:center;padding:16px 0 48px}
.selo{display:inline-flex;align-items:center;gap:6px;font:12px var(--mono);color:var(--ac2);background:#fbece4;border-radius:6px;padding:4px 8px}
.app h1{font-size:44px;line-height:1.08;font-weight:500;letter-spacing:-.02em;margin:16px 0 16px;max-width:15ch}
.lead{font-size:18px;line-height:28px;color:var(--t2);max-width:34rem;margin:0}
.cta{display:flex;gap:12px;flex-wrap:wrap;margin-top:28px}.btn.grande,.btn2.grande{height:48px;padding:0 20px;font-size:15px;margin:0}.btn[hidden]{display:none}
.ja[hidden]{display:none}.ja{display:inline-flex;align-items:center;gap:6px;color:#1f7a4d;font-size:14px;margin-top:16px}
.cel{justify-self:center;width:280px;border-radius:40px;background:#141414;padding:10px;box-shadow:0 24px 48px rgba(20,20,20,.18),0 2px 4px rgba(20,20,20,.12)}
.cel-tela{border-radius:31px;background:var(--bg);overflow:hidden;height:470px;padding-bottom:16px}
.cel-top{display:flex;align-items:center;gap:6px;background:#141414;color:#f2f2f0;padding:28px 16px 12px;font-size:14px}.cel-top svg{width:18px;height:18px}
.cel-tit{font-weight:500;font-size:16px;padding:16px 16px 10px}
.mini{display:grid;grid-template-columns:64px 1fr;gap:10px;margin:0 12px 8px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px;align-items:center}
.mini img{width:64px;height:64px;object-fit:contain;background:#fff;border-radius:8px}.mini div{display:flex;flex-direction:column;gap:4px;min-width:0}
.mt{font-size:12px;line-height:16px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.mp{font:500 15px var(--mono)}.mp i{font-style:normal;font-size:12px;color:var(--ac2)}
.cel-cupom{margin:4px 12px;display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--ac2);border:1.5px dashed rgba(196,71,15,.45);border-radius:8px;padding:6px 10px}
.sec{font-size:24px;font-weight:500;margin:16px 0 20px;letter-spacing:-.01em;scroll-margin-top:120px}
.benef{list-style:none;margin:0 0 48px;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.benef li{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;display:flex;flex-direction:column;gap:12px}
.bi{width:36px;height:36px;border-radius:10px;background:var(--raised);display:flex;align-items:center;justify-content:center;color:var(--t1)}.bi .ic{width:18px;height:18px}
.benef b{font-weight:500;font-size:15px}.benef p{margin:4px 0 0;font-size:14px;line-height:20px;color:var(--t2)}
.nota-app{font-size:13px;color:var(--t3);margin:24px 0 0;max-width:48rem}
@media(max-width:860px){.app .hero{grid-template-columns:1fr;gap:32px;padding:0 0 32px}.app h1{font-size:34px}.lead{font-size:16px;line-height:24px}
.cel{width:240px}.cel-tela{height:400px}.benef{grid-template-columns:1fr 1fr}.benef li{padding:16px}.cta .btn,.cta .btn2{flex:1 1 auto;justify-content:center}}
@media(max-width:420px){.benef{grid-template-columns:1fr}}

.so h2 .logo-so{width:36px;height:36px;border-radius:10px;background:var(--raised);display:inline-flex;align-items:center;justify-content:center}
.passos{grid-template-columns:1fr}.so ol.fones{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px}
.so ol.fones li{display:flex;flex-direction:column;align-items:center;gap:14px}
.pt{display:grid;grid-template-columns:28px 1fr;gap:10px;align-items:start;width:100%;max-width:200px}.pt p{margin:3px 0 0;font-size:14px;line-height:20px;color:var(--t2)}.pt b{font-weight:500;color:var(--t1)}
.fone{width:168px;height:340px;border-radius:30px;background:#141414;padding:7px;box-shadow:0 12px 28px rgba(20,20,20,.14)}
.fone-tela{position:relative;height:100%;border-radius:24px;overflow:hidden;background:#fff;font:9px/12px var(--sans);color:#141414}
.st{display:flex;justify-content:space-between;align-items:center;padding:7px 14px 3px;font-weight:600;font-size:9px}.st-i{display:flex;gap:2px}.st-i i{width:9px;height:6px;border-radius:1px;background:#141414}
.ios .st{padding-top:9px}
.ch-bar{display:flex;align-items:center;gap:4px;padding:4px 6px 6px}.ch-url{flex:1;display:flex;align-items:center;gap:4px;background:#f1f3f4;border-radius:12px;padding:5px 8px;font-size:9px}
.fone .ic{width:11px;height:11px}.ch-url .ic{width:9px;height:9px;color:#5f6368}
.alvo-c{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;width:20px;height:20px;box-shadow:0 0 0 2px var(--ac);background:#fbece4;color:var(--ac2)}
.pg{background:var(--bg);height:100%}.pg-top{display:flex;align-items:center;gap:4px;background:#141414;color:#f2f2f0;padding:7px 8px;font-weight:500}.pg-top i{width:9px;height:7px;border-radius:2px;background:#c2410c}
.pg-c{display:grid;grid-template-columns:30px 1fr;grid-template-rows:7px 7px;gap:4px 6px;margin:7px 8px 0;background:#fff;border:1px solid rgba(20,20,20,.08);border-radius:7px;padding:5px}
.pg-c i{grid-row:1/3;width:30px;height:30px;border-radius:4px;background:#ebebe8}.pg-c b{border-radius:3px;background:#ebebe8}.pg-c b+b{width:55%;background:#e9c6b3}
.menu{position:absolute;right:6px;top:44px;width:104px;background:#fff;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.18);padding:4px 0;display:flex;flex-direction:column}
.menu span{padding:5px 10px;display:flex;align-items:center;gap:5px}
.hl{background:#fbece4;color:var(--ac2);font-weight:600;box-shadow:inset 0 0 0 1.5px var(--ac)}
.dlg{position:absolute;left:12px;right:12px;top:110px;background:#fff;border-radius:14px;box-shadow:0 10px 28px rgba(0,0,0,.22);padding:12px;display:flex;flex-direction:column;align-items:center;gap:4px;text-align:center}
.dlg img{border-radius:8px}.dlg b{font-size:11px}.dlg small{font-size:8px;color:#4f4f4f;line-height:11px}.dlg-b{display:flex;gap:6px;margin-top:6px}.dlg-b span{padding:4px 9px;border-radius:12px}
.fone.and .dlg-b .hl{background:#1a73e8;color:#fff;box-shadow:0 0 0 2px var(--ac)}
.home-a .fone-tela,.home-a{}.fone.home-a .fone-tela{background:linear-gradient(#e6e6e2,#d6d6d0)}
.home{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px 6px;padding:16px 8px}.home i{width:100%;max-width:28px;aspect-ratio:1;border-radius:8px;background:rgba(255,255,255,.55);justify-self:center}
.home .meu{display:flex;flex-direction:column;align-items:center;gap:3px;justify-self:center;border-radius:10px;padding:3px;box-shadow:0 0 0 2px var(--ac);background:rgba(255,255,255,.4)}.home .meu img{border-radius:8px}.home small{font-size:6.5px;line-height:1.1;text-align:center}.home .meu{padding:2px;min-width:0;max-width:100%}.home .meu img{width:100%;max-width:28px;height:auto}
.sf-bar{position:absolute;left:0;right:0;bottom:30px;padding:6px 8px;background:rgba(248,248,248,.96);border-top:1px solid rgba(0,0,0,.08)}.sf-url{display:flex;align-items:center;justify-content:center;gap:4px;background:#e9e9eb;border-radius:9px;padding:5px;font-size:9px}
.sf-url .ic{width:8px;height:8px}
.sf-tool{position:absolute;left:0;right:0;bottom:0;height:30px;background:rgba(248,248,248,.96);display:flex;justify-content:space-around;align-items:center;color:#0062cc;font-size:14px}
.sf-tool .alvo-c{color:var(--ac2)}
.sheet{position:absolute;left:0;right:0;bottom:0;background:#f2f2f7;border-radius:12px 12px 0 0;padding:8px 8px 14px;display:flex;flex-direction:column;gap:3px;box-shadow:0 -6px 20px rgba(0,0,0,.15)}
.sheet>span{background:#fff;border-radius:7px;padding:6px 8px;display:flex;justify-content:space-between;align-items:center}
.sh-h{display:flex;gap:6px;align-items:center;padding:4px 2px 6px}.sh-h img{border-radius:5px}.sh-h small{color:#6b6b6b;font-size:7.5px}
.add{background:#f2f2f7;height:100%}.add-h{display:flex;justify-content:space-between;align-items:center;gap:4px;padding:8px 6px;color:#0062cc;font-size:8px}.add-h b{color:#141414;font-size:9px;white-space:nowrap}
.hl-t{color:var(--ac2);font-weight:600;padding:2px 5px;border-radius:5px;box-shadow:0 0 0 1.5px var(--ac);background:#fbece4}
.add-c{display:flex;gap:8px;align-items:center;background:#fff;border-radius:9px;margin:6px 8px;padding:8px}.add-c img{border-radius:9px}.add-c span{display:flex;flex-direction:column;gap:2px}.add-c small{color:#6b6b6b}
@media(max-width:1000px){.so ol.fones{grid-template-columns:repeat(2,minmax(0,1fr));gap:28px 12px}}
@media(max-width:420px){.fone{width:150px;height:304px}}
/* ===== Visual novo (dez/2026): fundo neutro, Archivo, preço de encarte, logo do cupom recortado ===== */
body{font-size:15px;line-height:22px}
.logo{gap:10px;font-size:18px}.logo b{font-weight:600;font-stretch:88%}.logo svg{width:30px;height:30px}
.top{height:64px}.busca{height:40px}.hdr-app{height:40px;border-color:#3a3a3a}.hdr-app:hover{border-color:#555}
.nichos a{border-radius:8px;padding:6px 12px}
.titulo h1,.review h1,.app h1,.sec,.redes2 h2,.achado h2,.baratas h2,.g-faq{font-weight:600;font-stretch:88%;letter-spacing:-.01em}
.titulo h1{font-size:28px;line-height:32px}
.meta,.rc-id span,.chat-dia,.filtros .n,.kicker,.selo,.cp-tipo,.so .tag{font-family:var(--sans);letter-spacing:0}
.btn{background:var(--ink);border-radius:10px}.btn:hover{background:#333}
.btn.grande{height:48px;padding:0 20px;font-size:16px}
/* filtros em pílulas */
.filtros{background:none;padding:0;gap:8px}
.filtros select,.chk{height:36px;border-radius:18px;background-color:var(--card);border:1px solid var(--line);color:var(--t2)}
.chk:has(input:checked){background:var(--ink);color:#fff;border-color:var(--ink)}
.filtros .n{font-size:14px}
/* card da grade */
#lista.grade{gap:16px}
.grade .oferta{border:0;border-radius:14px;transition:box-shadow .2s var(--ease)}
.grade .oferta:hover{box-shadow:0 0 0 1px rgba(20,20,20,.12),0 8px 20px rgba(20,20,20,.06)}
.grade .foto{position:relative;border-bottom:0;padding:12px}.grade .foto img{max-height:none}
.off-b{position:absolute;left:12px;top:12px;background:var(--ink);color:#fff;font-weight:600;font-stretch:80%;font-size:14px;line-height:20px;padding:2px 8px;border-radius:6px;font-variant-numeric:tabular-nums}
.grade .corpo{padding:4px 16px 0}
.cat{display:block;font-size:13px;line-height:18px;color:var(--t3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.grade h2{font-size:15px;line-height:20px;margin:2px 0 0;min-height:40px}
.grade .canhoto{border-top:0;padding:12px 16px 16px;gap:0;justify-content:flex-end}
.grade .canhoto:before,.grade .canhoto:after{display:none}
.pr{display:flex;align-items:flex-end;justify-content:space-between;gap:8px}
.pv{min-width:0}.pv s{display:block;font-size:13px;line-height:18px;color:var(--t3);font-variant-numeric:tabular-nums}
.por{font:700 32px/34px var(--sans);font-stretch:72%;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
.por .cifra{font-size:15px;font-weight:600;margin-right:3px;letter-spacing:0}.por .cent{font-size:18px}
.por.sp-por{font:500 15px/20px var(--sans)!important;color:var(--t2)}
.go{flex:none;width:40px;height:40px;border-radius:10px;background:var(--bg);color:var(--t1);display:grid;place-items:center;transition:background-color .15s var(--ease),color .15s var(--ease)}
.oferta:hover .go,.go:hover{background:var(--ink);color:#fff}.go:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.eco{font-size:13px;line-height:18px;color:var(--ok);margin-top:4px;font-variant-numeric:tabular-nums}
.tags{gap:6px;margin-top:12px;min-height:0}
.stub,.frete{display:inline-flex;align-items:center;gap:6px;font-size:13px;line-height:18px;padding:3px 10px 3px 8px;border-radius:6px;margin:0}
.stub{font-weight:500;color:#fff;background:var(--ac)}.frete{color:var(--t2);background:var(--bg)}
.stub .ic,.frete .ic{width:14px;height:14px}
/* canhoto das páginas de oferta */
.vitrine{border:0;background:var(--card)}.vitrine .canhoto{border-left:1.5px dashed rgba(20,20,20,.16)}
.vitrine .por{font-size:40px;line-height:42px}.vitrine .por .cifra{font-size:18px}.vitrine .por .cent{font-size:22px}
.review,aside .box,.rc,.so,.benef li,.mini{border-color:transparent}
/* Achado do dia */
.achado{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:40px;align-items:center;padding:8px 0 40px}
.kick{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--t2)}
.kick b{display:inline-flex;align-items:center;gap:6px;font-weight:500;color:var(--ac)}
.kick .dot{width:8px;height:8px;border-radius:50%;background:var(--ok);box-shadow:0 0 0 3px rgba(31,122,77,.15)}
.achado h2{font-size:40px;line-height:44px;margin:16px 0 12px}.achado h2.longo{font-size:32px;line-height:36px}.achado h2 a{text-decoration:none}.achado h2 a:hover{color:var(--ac2)}
.why{font-size:17px;line-height:26px;color:var(--t2);margin:0 0 12px;max-width:520px}
.pros{list-style:none;padding:0;margin:0 0 24px;display:flex;flex-wrap:wrap;gap:6px}.pros li{font-size:14px;line-height:20px;background:var(--card);border-radius:6px;padding:4px 10px}
.ach-b{display:flex;align-items:center;gap:16px;flex-wrap:wrap}.ach-b .btn{margin:0}
.lnk{font-size:15px;color:var(--t2);text-underline-offset:3px;text-decoration-color:rgba(20,20,20,.25)}
.facts{display:flex;gap:28px;margin-top:28px;padding-top:20px;border-top:1px solid var(--line);font-size:14px;color:var(--t2)}
.facts b{display:block;font-size:22px;line-height:26px;font-weight:700;font-stretch:75%;color:var(--t1);font-variant-numeric:tabular-nums}
.ach-f{position:relative;display:grid;place-items:center;background:#fff;border-radius:16px;aspect-ratio:5/4;overflow:hidden}
.ach-f img{width:76%;height:auto;aspect-ratio:1;object-fit:contain}
.etq{position:absolute;right:20px;bottom:20px;display:flex;color:#fff;filter:drop-shadow(0 6px 14px rgba(0,0,0,.14))}
.etq-l,.etq-r{background:var(--ac);display:flex;flex-direction:column;justify-content:center}
.etq-l{padding:12px 18px 12px 22px;border-radius:12px 0 0 12px;-webkit-mask:radial-gradient(circle 9px at 0 50%,#0000 98%,#000);mask:radial-gradient(circle 9px at 0 50%,#0000 98%,#000)}
.etq-r{padding:12px 18px 12px 16px;border-radius:0 12px 12px 0;border-left:2px dashed rgba(255,255,255,.55);font-size:13px;line-height:16px;-webkit-mask:radial-gradient(circle 9px at 100% 50%,#0000 98%,#000);mask:radial-gradient(circle 9px at 100% 50%,#0000 98%,#000)}
.etq-r b{font-size:22px;line-height:24px;font-weight:700;font-stretch:75%}
.etq-l s{font-size:13px;line-height:16px;opacity:.85}
.etq-v{font-weight:700;font-stretch:70%;font-size:44px;line-height:44px;font-variant-numeric:tabular-nums}.etq-v .cifra{font-size:20px;margin-right:4px;font-weight:600}.etq-v .cent{font-size:24px}
/* Até R$ 70 */
.baratas{background:var(--raised);border-radius:20px;padding:24px;margin-bottom:32px}
.b-h{margin-bottom:16px}.baratas h2{font-size:26px;line-height:30px;margin:0}.b-h p{margin:4px 0 0;color:var(--t2);font-size:14px}
.b-g{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.b-g .oferta{display:flex;flex-direction:column;border:0;border-radius:14px}
.b-g .foto{position:relative;border:0;padding:12px;aspect-ratio:1/1}.b-g .foto img{width:100%;height:100%}
.b-g .corpo{padding:4px 16px 0;flex:1}.b-g h2{font-size:15px;line-height:20px;font-weight:500;margin:2px 0 0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.b-g .canhoto{border:0;padding:12px 16px 16px}.b-g .canhoto:before,.b-g .canhoto:after{display:none}.b-g .por{font-size:26px;line-height:28px}
/* Redes */
.redes2{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.15fr) minmax(0,.85fr);gap:24px;align-items:center;background:var(--ink);color:#f2f2f0;border-radius:20px;padding:40px;margin:48px 0 0}
.redes2 h2{font-size:32px;line-height:36px;margin:0 0 12px}.r2-t p{margin:0 0 24px;color:#b5b5b5;font-size:16px;line-height:24px}
.r2-b{display:flex;flex-direction:column;gap:10px;align-items:flex-start}
.rbtn{display:inline-flex;align-items:center;gap:10px;height:44px;padding:0 18px;border-radius:10px;background:#fff;color:var(--t1);font-weight:500;text-decoration:none;transition:background-color .15s var(--ease)}.rbtn:hover{background:#e9e9e6}
.fone-r{background:#fff;color:var(--t1);border-radius:18px;padding:14px;box-shadow:0 12px 30px rgba(0,0,0,.35)}
.fr-h{display:flex;gap:12px;align-items:center;margin-bottom:14px;color:var(--t1);text-decoration:none}.fr-h .lg{flex:none}.fr-n{flex:1;min-width:0}.fr-n b{display:block;font-size:22px;line-height:26px;font-weight:700;font-stretch:88%}.fr-n small{display:block;font-size:13px;line-height:18px;color:var(--t3)}
.fr-go{flex:none;height:36px;padding:0 14px;border-radius:8px;display:inline-flex;align-items:center;color:#fff;font-size:14px;font-weight:600}.go-ig{background:#c4246c}.go-tt{background:#000}.go-tg{background:#1d75b0}.fr-h:hover .fr-go{filter:brightness(.88)}.fr-h:hover .go-tt{background:#333;filter:none}
.fr-feed{display:grid;grid-template-columns:repeat(3,1fr);gap:3px;border-radius:8px;overflow:hidden}.fr-feed img{width:100%;height:auto;aspect-ratio:4/5;object-fit:cover;display:block}
.r2-m{display:grid;gap:28px;min-width:0}.fr-v{display:flex;gap:16px;align-items:center;color:var(--t1);text-decoration:none;font-size:15px;line-height:22px}
.tt-capa{position:relative;flex:0 0 96px;border-radius:10px;overflow:hidden}.tt-capa img{display:block;width:100%;height:auto}
.tt-capa i{position:absolute;inset:0;margin:auto;width:36px;height:36px;border-radius:50%;background:rgba(0,0,0,.65)}.tt-capa i:after{content:"";position:absolute;left:14px;top:10px;border-left:12px solid #fff;border-top:8px solid transparent;border-bottom:8px solid transparent}
.fr-chat{background:#dfe8d6;border-radius:10px;padding:12px}
.fr-msg{background:#fff;border-radius:10px;padding:8px;font-size:13px;line-height:18px;display:flex;flex-direction:column;gap:2px}
.fr-msg img{width:100%;height:auto;aspect-ratio:16/9;object-fit:contain;border-radius:6px;margin-bottom:6px}
.fr-msg s{color:var(--t3)}.fr-cup{color:var(--ac)}
.fr-msg a{color:#1d75b0;text-align:center;border-top:1px solid var(--line);padding-top:6px;margin-top:6px;text-decoration:none;font-weight:500}
/* Como conferimos */
.como{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px;padding:40px 0 8px}
.como .n{display:block;font-weight:700;font-stretch:72%;font-size:28px;line-height:32px;color:var(--ac);margin-bottom:8px}
.como h2{font-size:16px;line-height:22px;font-weight:600;margin:0 0 6px}.como p{margin:0;color:var(--t2);font-size:14px;line-height:21px}
/* movimento leve: só transform (placa de vídeo), sem efeito no carregamento */
.btn-ig{background:#0074cc}.btn-tg{background:#1d75b0}.btn-ig:hover{background:#0062ad}.btn-tg:hover{background:#17679c}
@keyframes flutua{0%,100%{transform:translateY(0) rotate(var(--r))}50%{transform:translateY(-8px) rotate(var(--r))}}
@keyframes vibra{0%,86%,100%{transform:rotate(0)}88%{transform:rotate(-12deg)}90%{transform:rotate(10deg)}92%{transform:rotate(-8deg)}94%{transform:rotate(6deg)}96%{transform:rotate(0)}}
.fl-a{--r:-2deg;animation:flutua 6s ease-in-out infinite}.fl-b{--r:2deg;animation:flutua 6s ease-in-out -3s infinite}.fl-c{--r:1.5deg;animation:diagonal 6s ease-in-out -1.5s infinite}
@keyframes diagonal{0%,100%{transform:translate(-7px,2px) rotate(var(--r))}50%{transform:translate(7px,-6px) rotate(var(--r))}}
.hdr-app .ic{animation:vibra 5s ease-in-out 1.5s infinite;transform-origin:50% 60%}
@media(prefers-reduced-motion:reduce){.fl-a,.fl-b,.fl-c,.hdr-app .ic{animation:none}}
@media(max-width:1000px){.redes2{grid-template-columns:1fr 1fr}.r2-t{grid-column:1/-1}.b-g{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:860px){.achado{grid-template-columns:1fr;gap:20px;padding:0 0 28px}.ach-f{order:-1;aspect-ratio:16/11;display:flex;align-items:center;justify-content:flex-start;padding-left:12px}.ach-f img{width:auto;height:92%}
.achado h2,.achado h2.longo{font-size:26px;line-height:30px;margin-top:12px}.why{font-size:16px;line-height:24px}.facts{gap:20px}.facts b{font-size:19px}
.etq{right:12px;bottom:12px}.etq-l{padding:8px 12px 8px 16px}.etq-r{padding:8px 12px}.etq-v{font-size:30px;line-height:32px}.etq-r b{font-size:18px}
.grade .corpo,.b-g .corpo{padding:2px 12px 0}.grade .canhoto,.b-g .canhoto{padding:10px 12px 12px;flex-direction:column;align-items:stretch;flex-wrap:nowrap}.eco{font-size:12px;line-height:16px}
.por{font-size:24px;line-height:26px}.por .cifra{font-size:13px}.por .cent{font-size:15px}.go{width:36px;height:36px}
.grade h2{font-size:14px;line-height:19px;min-height:38px}.stub,.frete{font-size:12px;padding:2px 8px 2px 6px}
.baratas{padding:16px;border-radius:16px;margin:0 -4px 24px}.b-g{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:10px;scrollbar-width:none}.b-g .oferta{flex:0 0 46%;scroll-snap-align:start}
.redes2{grid-template-columns:1fr;padding:24px;border-radius:16px}.redes2 h2{font-size:26px;line-height:30px}.fl-a,.fl-b,.fl-c{--r:0deg}
.como{grid-template-columns:1fr;gap:20px}}
/* ===== Visual "cupom fiscal" (23/12/2026): amarelo de encarte, ofertas em tirinhas de papel térmico ===== */
:root{--bg:#ffd21f;--card:#fffdf6;--raised:rgba(17,17,17,.07);--line:rgba(17,17,17,.14);--t1:#111;--t2:#3d3d3d;--t3:#555;--ac:#d7261e;--ac2:#b81f18;--ink:#111;--y:#ffd21f;--nota:'Nota',ui-monospace,monospace}
body{background:var(--bg);overflow-x:clip}html{overflow-x:clip}
header{background:var(--bg);color:var(--t1);border-bottom:2px solid var(--ink)}
.top{height:72px}.logo b{font-weight:700;font-stretch:80%;font-size:23px}.logo svg{width:36px;height:36px}
.busca{background:var(--card);border:2px solid var(--ink);color:var(--t2)}#busca{color:var(--t1)}#busca::placeholder{color:#666}.busca:focus-within{box-shadow:0 0 0 3px rgba(17,17,17,.25)}
.hdr-app{color:var(--t1);border:2px solid var(--ink)}.hdr-app:hover{background:rgba(17,17,17,.06);border-color:var(--ink)}
.nichos a{color:var(--t1);font-weight:500;border-radius:999px;border:2px solid transparent}.nichos a:hover{color:var(--t1);border-color:var(--ink)}.nichos a.on{background:var(--ink);color:var(--y)}
.btn{background:var(--ink);color:var(--y)}.btn:hover{background:#2a2a2a}
.btn2{background:none;border:2px solid var(--ink);color:var(--t1);font-weight:600}.btn2:hover{background:rgba(17,17,17,.06)}
.btn.grande,.btn2.grande{height:56px;padding:0 24px;font-size:17px;border-radius:12px;font-weight:600}
.tick{background:var(--ink);color:var(--y);overflow:hidden;white-space:nowrap;font:500 13px/34px var(--nota)}
.tick div{display:inline-block;padding-left:100%;animation:corre 70s linear infinite}
@keyframes corre{to{transform:translateX(-100%)}}
/* topo da home */
.hero{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:48px;align-items:start;padding:8px 0 64px}
.h-t{font-weight:700;font-stretch:70%;font-size:clamp(56px,8.4vw,120px);line-height:.88;letter-spacing:-.02em;margin:0;text-transform:uppercase}
.h-t span{display:block;color:var(--ac)}
.lead{font-size:19px;line-height:28px;max-width:520px;margin:28px 0}.lead b{font-weight:600}
.acts{display:flex;gap:12px;flex-wrap:wrap}.acts .btn,.acts .btn2{margin:0}
.stats{display:flex;gap:32px;margin-top:40px;flex-wrap:wrap}.stats b{display:block;font-weight:700;font-stretch:70%;font-size:44px;line-height:44px}.stats span{font-size:14px}
.rec{position:relative;justify-self:center;width:100%;max-width:400px;transform:rotate(2deg);filter:drop-shadow(0 18px 28px rgba(0,0,0,.22));margin-top:16px}
.paper{background:var(--card);padding:28px 26px 36px;font:500 14px/22px var(--nota);
 -webkit-mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/16px 100%;mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/16px 100%;animation:imprime 2.4s steps(24) .3s both}
.paper a{text-decoration:none}
@keyframes imprime{from{clip-path:inset(0 0 100% 0)}to{clip-path:inset(0 0 0 0)}}
.slot{position:absolute;top:-10px;left:-14px;right:-14px;height:18px;border-radius:9px;background:var(--ink);z-index:2}
.p-c{text-align:center}.p-c b{font-size:16px}.hr{border-top:2px dashed var(--ink);margin:14px 0}
.row{display:flex;gap:8px}.row i{flex:1;border-bottom:2px dotted rgba(0,0,0,.35);transform:translateY(-6px)}.row.red{color:var(--ac)}
.p-ph{background:#fff;border:2px solid var(--ink);margin:12px 0;display:grid;place-items:center;aspect-ratio:4/3}.p-ph img{width:70%;height:90%;object-fit:contain}
.tot{display:flex;justify-content:space-between;align-items:baseline;margin-top:6px}
.tot .v{font:700 52px/52px var(--sans);font-stretch:70%}.tot .v .cifra{font-size:22px;margin-right:4px}.tot .v .cent{font-size:28px}
.eco{background:var(--ink);color:var(--y);text-align:center;padding:10px;margin:14px 0;font-size:15px}
.bar{height:56px;margin:18px 8px 6px;background:repeating-linear-gradient(90deg,#111 0 2px,#0000 2px 4px,#111 4px 7px,#0000 7px 9px,#111 9px 10px,#0000 10px 13px)}
.go-big{display:flex;justify-content:center;align-items:center;gap:8px;margin-top:14px;background:var(--ac);color:#fff;font:600 16px/48px var(--sans);border-radius:8px}
/* lista */
.titulo{border-top:4px solid var(--ink);padding-top:20px}
.titulo h1{font-weight:700;font-stretch:70%;font-size:52px;line-height:52px;text-transform:uppercase;letter-spacing:-.01em}
.filtros select,.chk{border:2px solid var(--ink);background-color:transparent;color:var(--t1);font-weight:500}
.filtros select{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%23111' stroke-width='2' viewBox='0 0 24 24'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E")}
.chk:has(input:checked){background:var(--ink);color:var(--y);border-color:var(--ink)}
.filtros .n{color:var(--t1);font-family:var(--nota);font-size:13px}
.subs{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 0}.subs a,.subs button{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border:2px solid var(--ink);border-radius:20px;background:transparent;color:var(--t1);font:600 15px var(--sans);text-decoration:none;cursor:pointer}
.subs a:hover,.subs button:hover{background:rgba(0,0,0,.08)}.subs a.on,.subs button[aria-pressed=true]{background:var(--ink);color:var(--y)}.subs a:focus-visible,.subs button:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.subs.tipos{margin-top:8px}.subs.tipos button{min-height:36px;padding:0 12px;border-width:1px;font-weight:500;font-size:14px}
#lista.grade{grid-template-columns:repeat(auto-fill,minmax(232px,1fr));gap:28px 20px;padding-top:8px}
.slip,.grade .slip,.b-g .slip{display:flex;flex-direction:column;background:var(--card);border:0;border-radius:0;padding:16px 16px 26px;transform:rotate(var(--tilt,0deg));transition:transform .2s var(--ease);box-shadow:none;overflow:visible;
 -webkit-mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/12px 100%;mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,#0000 90deg) 50%/12px 100%}
.slip:hover,.grade .slip:hover{transform:rotate(0) translateY(-4px);box-shadow:none}
.sl-h{display:flex;justify-content:space-between;gap:8px;font:500 11px/16px var(--nota);color:var(--t2);border-bottom:2px dashed var(--line);padding-bottom:8px}.sl-h span:last-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.slip .foto,.grade .slip .foto,.b-g .slip .foto{position:relative;aspect-ratio:1/1;display:grid;place-items:center;margin:10px 0;padding:0;background:#fff;border:0}
.slip .foto img{width:100%;height:100%;max-height:none;object-fit:contain}
.stamp{position:absolute;right:-2px;top:6px;transform:rotate(-14deg);border:3px solid var(--ac);color:var(--ac);font:700 15px/16px var(--sans);font-stretch:75%;padding:6px 8px;border-radius:6px;text-align:center;background:rgba(255,253,246,.75)}
.slip h2,.grade .slip h2,.b-g .slip h2{font-size:15px;line-height:20px;font-weight:500;margin:0 0 12px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:40px}
.slip h2 a{text-decoration:none}
.ln{display:flex;gap:6px;font:500 12px/18px var(--nota);color:var(--t2)}.ln i{flex:1;border-bottom:2px dotted rgba(0,0,0,.25);transform:translateY(-5px)}.ln s{text-decoration-thickness:1px}
.ln.off{color:var(--ac)}.ln.fg{margin-top:6px}
.sl-p{display:flex;align-items:flex-end;gap:8px;margin-top:auto;border-top:2px dashed var(--line);padding-top:10px}
.pl{font:500 12px/18px var(--nota);color:var(--t2);padding-bottom:6px}
.slip .por{flex:1;font:700 36px/36px var(--sans);font-stretch:70%}.slip .por .cifra{font-size:16px;margin-right:3px}.slip .por .cent{font-size:20px}
.slip .go{width:40px;height:40px;border-radius:50%;background:var(--ink);color:var(--y)}.slip:hover .go{background:var(--ac);color:#fff}
.oferta.sp{background:var(--card)}
.slip.pk.az{min-width:0;display:flex;flex-direction:column;transform:none}.pk.az h3{font-size:26px;line-height:27px}.pk.az h3 a{color:inherit;text-decoration:none}.pk.az h3 a:hover{text-decoration:underline}.pk.az .az-pq{flex:1;margin-bottom:14px}.pk.az .az-b{justify-content:center;text-align:center}.az-c[hidden]{display:none!important}
.pk>.az-v{margin:0}.az-v .yt{min-height:200px}.az-v .yt img{position:absolute;left:0;top:50%;height:133.4%;transform:translateY(-50%)}.pk.az .az-cr{font-size:12px;line-height:18px;margin-top:8px;margin-bottom:10px}.az-v .yt .play{inset:auto auto 12px 12px;margin:0;width:52px;height:52px}.yt:hover .play{background:var(--ac);color:#fff}
.az-t .slip.pk.az>*{margin-left:0;margin-right:0}.az-t .slip.pk.az h3{margin-top:0;margin-bottom:6px}
.az-p{border-top:2px dashed var(--line);padding-top:12px}.az-de{display:flex;gap:10px;align-items:center;font-size:15px;line-height:22px;color:var(--t2)}.az-de b{background:var(--ac);color:#fff;font-weight:600;font-size:14px;padding:0 8px}.az-p small{display:block;font-size:13px;line-height:18px;color:var(--t2);margin-top:4px}.pk.az .az-b{margin-top:14px;background:var(--ac);color:#fff}.pk.az .az-s{align-self:flex-start;background:var(--y);color:var(--ink);font-weight:600;font-size:15px;line-height:28px;padding:0 10px}
/* um item só na faixa da Amazon: vídeo grande de um lado, texto do outro */
@media(min-width:861px){.amazon .pk-g:has(>.az-c:only-child){grid-template-columns:1fr}.amazon .az-c:only-child:not([hidden]){display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);grid-template-rows:1fr auto auto auto auto 1fr;column-gap:32px;padding:0 32px 0 0}.amazon .az-c:only-child>*{grid-column:2;margin-left:0;margin-right:0}.amazon .az-c:only-child .az-v{grid-column:1;grid-row:1/-1;align-self:stretch}.amazon .az-c:only-child .az-v .yt{height:100%;min-height:340px}.amazon .az-c:only-child .az-cr{grid-row:6;align-self:end}.amazon .az-c:only-child .az-s{grid-row:2;justify-self:start}.amazon .az-c:only-child h3{grid-row:3;font-size:38px;line-height:40px}.amazon .az-c:only-child .az-pq{grid-row:4;font-size:18px;line-height:26px}.amazon .az-c:only-child .az-b{grid-row:5;justify-self:start}}
@media(max-width:860px){.viagens.amazon .slip.pk.az-c:only-child{flex:0 0 100%}}
.az-n{font-size:13px;line-height:18px;color:var(--t2);margin:18px 0 0}.az-m{margin:24px 0 0;text-align:center}
.az-q{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 4px}.az-q b{width:100%}.az-q button{font:500 14px/20px var(--sans);min-height:44px;padding:8px 14px;border:2px solid var(--ink);border-radius:10px;background:none;color:var(--ink);cursor:pointer}.az-q button[aria-pressed=true]{background:var(--ink);color:var(--y)}
.az-t{padding:28px 0;border-top:2px solid var(--ink);scroll-margin-top:80px}.az-t>h2{margin:0 0 6px}.az-t>p{margin:0 0 14px}
.marca-sp{font:800 34px/34px var(--sans);font-stretch:70%;text-transform:uppercase;color:var(--ink);text-align:center;overflow-wrap:anywhere}.slip.sp .foto,.grade .slip.sp .foto,.b-g .slip.sp .foto{background:var(--y);aspect-ratio:16/9;text-decoration:none}.review .marca-sp{font-size:56px;line-height:56px}.sp-g{font-size:14px;line-height:20px;color:var(--t2);margin:0 0 14px;flex:1}.sp-b{width:100%;box-sizing:border-box;justify-content:center;text-align:center;font-size:14px;padding:12px 8px}
.baratas{background:rgba(17,17,17,.06);border-radius:0;border-top:4px solid var(--ink);padding:20px 0 28px;background:none}
.baratas h2{font-weight:700;font-stretch:70%;font-size:40px;line-height:40px;text-transform:uppercase}.b-g{gap:20px}
.baratas.campea,.baratas.amazon{border-top:0;padding-top:0}.campea .b-h h2{font-size:56px;line-height:52px}
html{overflow-x:clip}
/* recordistas: faixa preta de lado a lado e moldura de ouro com um reflexo que passa */
.recordes{background:var(--ink);color:#fff;margin:0 calc(50% - 50vw) 40px;padding:36px max(24px,calc(50vw - 536px)) 44px}
.recordes .b-h{display:flex;align-items:center;gap:16px;margin-bottom:24px}.recordes .b-h>.trofeu{width:68px;height:68px;flex:none}
.recordes .b-h h2{margin:0;color:#f7c948;font-weight:700;font-stretch:70%;font-size:48px;line-height:46px;text-transform:uppercase}.recordes .b-h p{color:#d6d6d0;margin:6px 0 0}
.ouro{position:relative;overflow:hidden;display:flex;flex-direction:column;min-width:0;padding:0 7px 7px;border-radius:12px;background:linear-gradient(135deg,#fff0a8,#e0a21b 22%,#a86d08 45%,#f7d160 62%,#c1830f 82%,#ffe68a)}
.ouro:before{content:"";position:absolute;top:-20%;bottom:-20%;left:0;width:45%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.75),transparent);transform:translateX(-160%) skewX(-18deg);animation:reluz 6s ease-in-out infinite}
.ouro:nth-child(2):before{animation-delay:.35s}.ouro:nth-child(3):before{animation-delay:.7s}.ouro:nth-child(4):before{animation-delay:1.05s}
@keyframes reluz{0%,55%{transform:translateX(-160%) skewX(-18deg)}85%,100%{transform:translateX(330%) skewX(-18deg)}}
.ouro-t{position:relative;display:flex;align-items:center;gap:8px;margin:0;padding:8px 6px;color:#1c1300;font-weight:600;font-size:15px;line-height:20px}.ouro-t .trofeu{width:26px;height:26px;flex:none}.ouro-t b{margin-left:auto;font-weight:700;font-stretch:70%;font-size:32px;line-height:30px}
.ouro-t .trofeu [fill="#f2b81f"]{fill:#1c1300}.ouro-t .trofeu [fill="#c98a12"]{fill:#1c1300}.ouro-t .trofeu g{stroke:#1c1300}
.b-g .slip .foto img{aspect-ratio:1/1;min-width:0;min-height:0}
.recordes .ouro .slip{position:relative;flex:1;color:var(--t1);transform:none}
@media(max-width:860px){.campea .ln.off{display:flex}.campea .b-g .slip{flex-basis:58%}.campea .b-h h2{font-size:42px;line-height:40px}.recordes{padding:28px 16px 32px}.recordes .b-h h2{font-size:36px;line-height:35px}.recordes .b-h>.trofeu{width:52px;height:52px}.recordes .ouro{flex:0 0 62%;scroll-snap-align:start}}
@media(prefers-reduced-motion:reduce){.ouro:before{animation:none;opacity:0}}
/* redes */
.redes2{border-radius:0;margin:56px -24px 0;padding:56px 48px}
.redes2 h2{color:var(--y);font-weight:700;font-stretch:70%;font-size:60px;line-height:56px;text-transform:uppercase}
.rbtn{background:var(--y);color:var(--ink);font-weight:600}.rbtn:hover{background:#ffe066}
.como .n{color:var(--ac)}.como{border-top:4px solid var(--ink);margin-top:48px}
/* páginas internas */
.review,aside .box,.rc,.so,.benef li,.mini{background:var(--card);border-color:transparent}
.av{background:var(--y)}
footer{background:var(--ink);border-top:0}footer div{color:#9a9a9a}footer a{color:#d0d0d0}
@media(max-width:860px){.hero{grid-template-columns:1fr;gap:36px;padding-top:0}.lead{font-size:17px;line-height:26px}.stats b{font-size:34px;line-height:34px}
 .rec{transform:rotate(1deg);max-width:94%}.slot{left:-8px;right:-8px}.titulo h1{font-size:38px;line-height:38px}
 #lista.grade{grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 12px}.slip,.grade .slip,.b-g .slip{padding:12px 12px 22px}.slip .por{font-size:28px;line-height:28px}.slip .go{display:none}
 .sl-h span:last-child,.ln.off{display:none}.redes2{margin:40px -16px 0;padding:32px 20px}.redes2 h2{font-size:42px;line-height:40px}.b-g .slip{flex:0 0 46%}}
.b-g .slip h2{text-transform:none;font-stretch:100%;font-weight:500;letter-spacing:0}
/* viagens */
.v-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:28px 20px;padding-top:20px}
.slip.viagem{color:var(--t1);text-decoration:none}.slip.viagem:focus-visible{outline:3px solid var(--ink);outline-offset:-3px}
.v-ico{display:grid;place-items:center;height:120px;color:var(--ink)}.slip.viagem:hover .v-ico{color:var(--ac)}
.viagem h3{margin:0 0 6px;font-weight:700;font-stretch:80%;font-size:22px;line-height:24px}
.v-t{font-size:14px;line-height:20px;color:var(--t2);margin-bottom:14px}
.v-b{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:auto;border-top:2px dashed var(--line);padding-top:12px;font-weight:600;font-size:15px}
.pk-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:28px 20px;padding-top:20px}
.slip.pk{color:var(--t1);text-decoration:none;padding:0 0 26px}.slip.pk:focus-visible{outline:3px solid var(--ink);outline-offset:-3px}
.pk>*{margin-left:16px;margin-right:16px}.pk .pk-f{position:relative;display:block;margin:0 0 14px;aspect-ratio:16/10;background:#cfe3ea}.pk-f img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.pk-f b{position:absolute;left:0;bottom:12px;background:var(--y);color:var(--ink);font:600 13px/28px var(--sans);padding:0 12px}
.pk h3{margin-top:0;margin-bottom:6px;font-weight:700;font-stretch:75%;font-size:30px;line-height:30px}
.pk p{margin-top:0;margin-bottom:10px;font-size:14px;line-height:20px;color:var(--t2)}.pk p b{color:var(--t1);font-weight:600;font-size:15px}
.pk-p{display:flex;align-items:flex-end;margin-top:auto;border-top:2px dashed var(--line);padding-top:12px}.pk-p s{font-size:14px;color:var(--t2)}.pk-p small{font-size:13px;color:var(--t2)}.slip.pk .por{font-size:42px;line-height:42px}
.btn.pk-b{margin-top:12px;justify-content:center;background:var(--ac);color:#fff}.pk:hover .pk-b{background:var(--ac2)}
.slip.viagem .v-f{margin:0 0 14px;overflow:hidden}
.slip.viagem.vfull{position:relative;overflow:hidden;min-height:400px;justify-content:flex-end;padding:20px;color:#fff;background:#1b2a33}
.vfull .v-f{position:absolute;inset:0;margin:0;aspect-ratio:auto;z-index:0}.vfull .v-f::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.35) 0,rgba(0,0,0,0) 30%,rgba(0,0,0,.15) 50%,rgba(0,0,0,.82) 100%)}
.vfull>*:not(.v-f){position:relative;z-index:1}.vfull .sl-h{position:absolute;top:16px;left:16px;right:auto;border:0;padding:4px 10px;background:var(--y);color:var(--ink);font-weight:700}.vfull .sl-h span:last-child{display:none}
.vfull h3{color:#fff;font-size:26px;line-height:28px;text-shadow:0 1px 8px rgba(0,0,0,.4)}.vfull .v-t{color:rgba(255,255,255,.9)}
.vfull .v-b{border:0;margin-top:4px;padding:0 16px;min-height:44px;background:var(--y);color:var(--ink);border-radius:22px}.slip.viagem.vfull:hover .v-b{background:#fff}
.slip.viagem.vfull:hover .v-f img{animation-play-state:paused;transform:scale(1.14)}.v-f img{animation:vzoom 14s ease-in-out infinite alternate;transform-origin:50% 60%}.slip.viagem:nth-child(2n) .v-f img{animation-delay:-7s;transform-origin:30% 40%}
@keyframes vzoom{from{transform:scale(1)}to{transform:scale(1.12)}}@media(prefers-reduced-motion:reduce){.v-f img{animation:none}}
.pk-o{margin-top:48px}.pk-x{margin-bottom:56px}.pk-sec{margin-top:40px}.pk-sec .pk-bar{margin-top:12px}.pk-sec .slip.pk[hidden]{display:none}.pk-pais{display:block;font:500 14px/20px var(--sans);font-stretch:100%;color:var(--t2);margin-top:2px}.pk-c,.pk-c a{font-size:12px;line-height:18px}
.v-n{font-size:14px;line-height:21px;color:var(--t2);max-width:720px;margin:24px 0 0}
@media(max-width:860px){.v-g{grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 12px}.v-ico{height:88px}.v-ico svg{width:52px;height:52px}.viagem h3{font-size:19px;line-height:21px}.slip.viagem.vfull{min-height:300px;padding:14px}.vfull h3{font-size:21px;line-height:23px}.vfull .v-t{font-size:13px;line-height:18px}.vfull .v-b{padding:0 12px;font-size:14px;white-space:nowrap;min-height:40px}.v-g .slip:first-child:nth-last-child(odd){grid-column:1/-1}
 .pk-g{grid-template-columns:1fr;gap:24px}.viagens .pk-g{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}.viagens .slip.pk{flex:0 0 78%;padding:0 0 22px}
 .viagens .v-g{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}.viagens .slip{flex:0 0 46%;scroll-snap-align:start}}
@media(prefers-reduced-motion:reduce){.tick div,.paper{animation:none}}
"""


# Google Analytics (25/12): só carrega depois do "OK" no aviso e só no domínio de verdade (prévia não conta visita).
# Cada clique que leva para a loja vira o evento "clique_oferta", com oferta, loja e página.
GA_ID = "G-D9GYTNFWXB"
POR_LINK = {}
CK_CSS = """
.ck{position:fixed;left:16px;bottom:16px;z-index:20;width:min(400px,calc(100% - 32px));background:var(--card);color:var(--t1);border:2px solid var(--ink);border-radius:12px;padding:14px 16px;box-shadow:0 6px 0 rgba(17,17,17,.18)}
.ck{display:flex;align-items:center;gap:14px}.ck[hidden]{display:none}.ck p{margin:0;font-size:14px;line-height:20px;flex:1}
.ck button,.ck-t{height:44px;padding:0 20px;border-radius:10px;border:2px solid var(--ink);background:var(--ink);color:var(--y);font:600 15px var(--sans);cursor:pointer}.ck button:hover,.ck-t:hover{background:#2a2a2a}
.ck button:focus-visible,.ck-t:focus-visible{outline:3px solid var(--ac);outline-offset:2px}

@media(max-width:560px){.ck{left:8px;bottom:8px;width:calc(100% - 16px);padding:12px}}
"""
# Mesmo CSS em todas as páginas, com nome por conteúdo: o navegador baixa uma vez
# e o reaproveita sem servir estilos antigos depois de uma atualização.
# CTA explícito de compra, inclusive no celular (a regra anterior escondia .go).
CONVERSAO_CSS = """
.slip .sl-p{flex-wrap:wrap;align-items:baseline}
.slip .sl-p .por{min-width:0;overflow-wrap:anywhere}
.slip .sl-p .go{box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:6px;flex:0 0 100%;width:100%;min-height:44px;height:auto;padding:8px 6px;border-radius:9px;text-align:center;font:600 14px/18px var(--sans);white-space:normal;text-decoration:none}
.slip .sl-p .go:focus-visible{outline:3px solid var(--ac);outline-offset:2px}
.slip .sl-p .go .ic{width:16px;height:16px;flex:none}
.compra-atalhos{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.compra-atalhos a{display:inline-flex;align-items:center;min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:9px;background:var(--card);color:var(--t1);font-size:14px;font-weight:600;text-decoration:none}
.compra-atalhos a:hover,.compra-atalhos a:focus-visible{border-color:var(--ink);text-decoration:underline}
.compartilhar-oferta{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:12px 0 20px}
.compartilhar-oferta .btn2{margin:0;min-height:44px}.compartilhar-oferta button[hidden]{display:none}.compartilhar-oferta [role=status]{color:var(--t2);font-size:13px}
"""
CSS_COMPLETO = FONT_FACE + CSS + CK_CSS + CONVERSAO_CSS
CSS_ARQUIVO = "vale-" + hashlib.sha256(CSS_COMPLETO.encode("utf-8")).hexdigest()[:12] + ".css"
CK_HTML = """<section class="ck" id="ck" aria-label="Aviso de cookies" hidden><p>Usamos cookies para saber quais ofertas fazem mais sucesso e melhorar o site. <a href="/cookies/">Saiba mais</a></p>
<button type="button" id="ck-ok">OK</button></section>"""
GA_JS = """<script>
(function(){var G='__ID__',K='vc-cookies',b=document.getElementById('ck'),on=0,w=window,d=document;
function ler(){try{return localStorage.getItem(K)}catch(x){return null}}
function gravar(v){try{localStorage.setItem(K,v)}catch(x){}}
w.dataLayer=w.dataLayer||[];function gtag(){dataLayer.push(arguments)}
function ligar(){w['ga-disable-'+G]=false;if(on||!/(^|\\.)valeocupom\\.com\\.br$/.test(location.hostname))return;on=1;
gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'granted'});
gtag('js',new Date());gtag('config',G,{allow_google_signals:false,allow_ad_personalization_signals:false});
var s=d.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id='+G;d.head.appendChild(s)}
function desligar(){w['ga-disable-'+G]=true;d.cookie.split(';').forEach(function(c){var n=c.split('=')[0].trim();if(/^_ga/.test(n))['','; domain=.valeocupom.com.br'].forEach(function(x){d.cookie=n+'=; max-age=0; path=/'+x})})}
var v=ler();if(v=='1')ligar();else if(v!='0')b.hidden=false;
var t=d.getElementById('ck-t');
function rot(){if(t)t.textContent=ler()=='1'?'Desligar a contagem':ler()=='0'?'Ligar a contagem':'Não quero ser contado'}
function mudar(v){gravar(v);b.hidden=true;v=='1'?ligar():desligar();rot();var m=d.getElementById('ck-m');if(m)m.textContent=v=='1'?'Contagem ligada neste navegador.':'Pronto, sua visita não é contada neste navegador.'}
d.getElementById('ck-ok').addEventListener('click',function(){mudar('1')});rot();
if(t)t.addEventListener('click',function(){mudar(ler()=='0'?'1':'0')});
function clique(e){if(!on||w['ga-disable-'+G]||(e.type=='auxclick'&&e.button!=1))return;var a=e.target.closest('a[data-o]');if(!a)return;
var pos=a.classList.contains('go')?'card':a.closest('.hero')?'destaque':a.closest('.vitrine')?'pagina_oferta':'outros';
gtag('event','clique_oferta',{oferta:a.dataset.o,loja:a.dataset.l,pagina:location.pathname,posicao:pos,transport_type:'beacon'})}
d.addEventListener('click',clique);d.addEventListener('auxclick',clique)})();
</script>""".replace("__ID__", GA_ID)


def _por_link():
    ps = [p for p in db["produtos"] if p.get("link") and p.get("titulo")]
    return {e(u): p for p in ps for u in {p["link"], amz_link(p["link"]) if "amazon.com.br" in p["link"] else p["link"]}}


def marcar_cliques(html):
    """Põe o nome da oferta e a loja em cada link de afiliado, para o Analytics saber o que foi clicado."""
    global POR_LINK
    POR_LINK = POR_LINK or _por_link()

    def f(m):
        href = m[1]
        p = POR_LINK.get(href)
        if p:
            nome, loja = p["titulo"], p["loja"]
        elif "awin1.com" in href:
            ref = re.search(r"clickref=([^&]+)", href)
            nome, loja = "Viagem: " + (ref[1] if ref else "atalho"), "Simbye" if "awinmid=107814" in href else "Decolar"
        elif "amazon.com.br" in href:
            asin = re.search(r"/dp/(\w{10})", href)
            nome, loja = next(("Amazon: " + x["nome"] for x in _json("amazon.json", "itens") if asin and asin[1] in x["link"]), "Vitrine da Amazon"), "Amazon"
        else:
            return m[0]
        return m[0][:-1] + f' data-o="{e(nome[:100])}" data-l="{e(loja)}">'
    return re.sub(r'<a [^>]*?href="([^"]+)"[^>]*rel="sponsored noopener"[^>]*>', f, html)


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
            "start_url": "/?app=1", "scope": "/", "display": "standalone", "background_color": "#ffd21f", "theme_color": "#ffd21f", "lang": "pt-BR",
            "icons": [{"src": "/icon-192-v2.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512-v2.png", "sizes": "512x512", "type": "image/png"},
                      {"src": "/icon-maskable-v2.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}

SW = """const C='vc-v2';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(['/','/icon-192-v2.png','/__CSS__'])))});
self.addEventListener('activate',e=>e.waitUntil(clients.claim()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
e.respondWith(fetch(r).then(res=>{const cp=res.clone();caches.open(C).then(c=>c.put(r,cp));return res}).catch(()=>caches.match(r).then(m=>m||caches.match('/'))))});
""".replace("__CSS__", CSS_ARQUIVO)


# Verão (pedido do Marcelo em 24/12): de dezembro a março, aba "Verão", página /verao/ e faixa no alto da home.
VERAO_CATS = ("Ar e ventilação", "Verão e piscina")
VERAO_NO_AR = HOJE_BR.month in (12, 1, 2, 3)


def verao():
    """Ofertas de verão, alternando ventilação e piscina/praia, das de maior desconto para as de menor."""
    grupos = [sorted([p for p in produtos if p.get("cat") == c], key=desconto, reverse=True) for c in VERAO_CATS]
    return [g[i] for i in range(max(map(len, grupos))) for g in grupos if i < len(g)]


# Volta às aulas (pedido do Marcelo em 25/12): de dezembro a fevereiro, aba, página /volta-as-aulas/ e faixa na home.
# Entram as categorias abaixo e o que tiver "aulas": true (tênis infantil ou de escola; false tira, ex.: mochila de viagem).
AULAS_CATS = ("Bolsas e mochilas", "Tênis", "Lancheiras e garrafas", "Material escolar", "Mesa de estudo")
AULAS_SEMPRE = ("Bolsas e mochilas", "Lancheiras e garrafas", "Material escolar", "Mesa de estudo")
AULAS_MARCAS = ("nike", "adidas", "puma", "olympikus", "bibi", "molekinho", "faber-castell", "stanley")
AULAS_NO_AR = HOJE_BR.month in (12, 1, 2)
AULAS_ANO = HOJE_BR.year + (HOJE_BR.month == 12)


def aulas():
    """Uma oferta de cada tipo por vez. Dentro do tipo, na faixa de R$ 100 a R$ 300 (paga mais por venda) vêm primeiro as de
    marca conhecida, depois as com ganhos extras; o resto segue pelo maior desconto."""
    ok = [p for p in produtos if p.get("aulas", p.get("cat") in AULAS_SEMPRE)]

    def chave(p):
        marca = any(m in p["titulo"].lower() for m in AULAS_MARCAS)
        extra = (p.get("origem") or "").startswith("ganhos extras")
        return (0 if marca else 1 if extra else 2) if 100 <= p["preco"] <= 300 else 2, -desconto(p)
    grupos = [sorted([p for p in ok if p.get("cat") == c], key=chave) for c in AULAS_CATS]
    return [g[i] for i in range(max(map(len, grupos))) for g in grupos if i < len(g)]


# Viagens (24/12): Decolar, anunciante 102459 na Awin, conta 3191552. A comissão só conta pelo link da Awin.
# Os pacotes com preço ficam em viagens.json e são conferidos no Chrome (passos no REVISAO.md). Pacote sem conferência há mais
# de PACOTE_DIAS dias, ou com ida a menos de 5 dias, some sozinho; com menos de 3 no ar, voltam só os atalhos.
# Regra do programa: nada de anúncio pago levando direto para a Decolar nem com o nome dela como palavra-chave.
DECOLAR = "https://www.awin1.com/cread.php?awinmid=102459&awinaffid=3191552"
_ico = lambda d: f'<svg viewBox="0 0 24 24" width="72" height="72" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg>'
VIAGENS = [  # nome, texto, botão, caminho na Decolar, código que aparece no relatório da Awin, ícone
    ("Passagens aéreas", "Compare voos de várias companhias para a mesma data", "Buscar voos", "/passagens-aereas/", "voos",
     _ico('<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>')),
    ("Hotéis e pousadas", "Filtre por preço, bairro e nota dos hóspedes", "Buscar hotéis", "/hoteis/", "hoteis",
     _ico('<path d="M2 4v16M2 8h18a2 2 0 0 1 2 2v10M2 17h20M6 8v9"/>')),
    ("Pacotes com voo e hotel", "Passagem e hospedagem na mesma compra", "Ver pacotes", "/pacotes/", "pacotes",
     _ico('<rect x="4" y="7" width="16" height="14" rx="2"/><path d="M9 7V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3M9 7v14M15 7v14"/>')),
    ("Aluguel de carro", "Compare locadoras na cidade de destino", "Buscar carros", "/carros/", "carros",
     _ico('<path d="M5 11l1.5-4.5A2 2 0 0 1 8.4 5h7.2a2 2 0 0 1 1.9 1.5L19 11M5 11h14a2 2 0 0 1 2 2v4H3v-4a2 2 0 0 1 2-2zM5 17v2M19 17v2M7 14h.01M17 14h.01"/>'))]
VIAGENS_VERAO = ("Viagens de verão", "A seleção da Decolar para as férias de verão", "Ver seleção", "/ofertas-viagens/viagens-verao", "verao",
                 _ico('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'))


# Fotos dos cartões de atalho de viagem (Wikimedia Commons; crédito no rodapé de /viagens/). Pedido do Marcelo em 28/12: nada de cartão sem imagem.
FOTOS_V = {
    'verao': ('https://upload.wikimedia.org/wikipedia/commons/thumb/2/20/Praia_do_Espelho.jpg/960px-Praia_do_Espelho.jpg', 'https://commons.wikimedia.org/wiki/File:Praia_do_Espelho.jpg', 'Gabriel Castaldini', 'CC BY-SA 3.0', 'Praia do Espelho, na Bahia', 'Praia do Espelho'),
    'voos': ('https://upload.wikimedia.org/wikipedia/commons/thumb/a/a3/Airplane_wing_sky_and_clouds.jpg/960px-Airplane_wing_sky_and_clouds.jpg', 'https://commons.wikimedia.org/wiki/File:Airplane_wing_sky_and_clouds.jpg', 'Tobias1984', 'CC BY-SA 3.0', 'Asa de avião sobre as nuvens', 'Asa de avião'),
    'hoteis': ('https://upload.wikimedia.org/wikipedia/commons/thumb/9/9a/Negombo_Beach_resort_pool_%28Unsplash%29.jpg/960px-Negombo_Beach_resort_pool_%28Unsplash%29.jpg', 'https://commons.wikimedia.org/wiki/File:Negombo_Beach_resort_pool_(Unsplash).jpg', 'Recal Media', 'CC0', 'Piscina de hotel à beira-mar', 'Piscina de hotel'),
    'pacotes': ('https://upload.wikimedia.org/wikipedia/commons/thumb/9/99/Piscinas_Naturais_de_Porto_de_Galinhas_-_Pernambuco.jpg/960px-Piscinas_Naturais_de_Porto_de_Galinhas_-_Pernambuco.jpg', 'https://commons.wikimedia.org/wiki/File:Piscinas_Naturais_de_Porto_de_Galinhas_-_Pernambuco.jpg', 'Beto Quissak', 'CC BY-SA 4.0', 'Piscinas naturais de Porto de Galinhas', 'Porto de Galinhas'),
    'carros': ('https://upload.wikimedia.org/wikipedia/commons/thumb/7/79/Rodovia_Rio_Santos.JPG/960px-Rodovia_Rio_Santos.JPG', 'https://commons.wikimedia.org/wiki/File:Rodovia_Rio_Santos.JPG', 'Cacobianchi', 'domínio público', 'Rodovia Rio-Santos à beira-mar', 'Rodovia Rio-Santos'),
    'tiqets': ('https://upload.wikimedia.org/wikipedia/commons/thumb/6/66/Bondinho_do_P%C3%A3o_de_A%C3%A7%C3%BAcar_by_Diego_Baravelli.jpg/960px-Bondinho_do_P%C3%A3o_de_A%C3%A7%C3%BAcar_by_Diego_Baravelli.jpg', 'https://commons.wikimedia.org/wiki/File:Bondinho_do_P%C3%A3o_de_A%C3%A7%C3%BAcar_by_Diego_Baravelli.jpg', 'Diego Baravelli', 'CC BY-SA 4.0', 'Bondinho do Pão de Açúcar', 'Bondinho do Pão de Açúcar'),
    'klook': ('https://upload.wikimedia.org/wikipedia/commons/thumb/3/32/Tour_boat_Discover_off_Arraial_do_Cabo%2C_Brazil.jpg/960px-Tour_boat_Discover_off_Arraial_do_Cabo%2C_Brazil.jpg', 'https://commons.wikimedia.org/wiki/File:Tour_boat_Discover_off_Arraial_do_Cabo,_Brazil.jpg', 'Wilfredo Rodríguez', 'CC0', 'Barco de passeio em Arraial do Cabo', 'Arraial do Cabo'),
}


def viagens():
    return ([VIAGENS_VERAO] if VERAO_NO_AR else []) + VIAGENS


PACOTE_DIAS = 2


def pacotes():
    arq = BASE / "viagens.json"
    if not arq.exists():
        return []
    ps = [p for p in json.loads(arq.read_text(encoding="utf-8"))["pacotes"] if p.get("ativo") and (HOJE_BR - date.fromisoformat(p["conferido"])).days <= PACOTE_DIAS
          and (date.fromisoformat(p["ida"]) - HOJE_BR).days >= 5]
    return sorted(ps, key=lambda p: p["rank"]) if len(ps) >= 3 else []


def decolar_link(caminho, ref):
    from urllib.parse import quote
    return f"{DECOLAR}&clickref={ref}&ued={quote('https://www.decolar.com' + caminho, safe='')}"


# Subseções da parte de bike (pedido do Marcelo em 24/12): botões no alto de /esporte-e-ciclismo/ e uma página para cada.
BIKE = "Esporte e ciclismo"
ACESSORIOS_CATS = ("Bombas e compressores", "Faróis de bike", "Lanternas traseiras", "Ciclocomputador, GPS e luzes", "Acessórios para bike",
                   "Capacetes e proteção", "Peças e componentes", "Ferramentas e manutenção")
SUBSECOES = [("Bicicletas", "bicicletas", ("Bicicletas",)), ("Acessórios de bike", "acessorios", ACESSORIOS_CATS)]


def subsecao(cats):
    """Ofertas de bike dessas categorias, na ordem das categorias e, dentro de cada uma, do maior desconto para o menor."""
    return [p for c in cats for p in sorted([p for p in produtos if p["nicho"] == BIKE and p.get("cat") == c], key=desconto, reverse=True)]


def sub_nav(url):
    """Botões das subseções; na página de acessórios, também um botão por tipo, que usa o filtro de categoria."""
    base = f"/{slug(BIKE)}/"
    if url == "/volta-as-aulas/":
        cs = [c for c in AULAS_CATS if any(p.get("cat") == c for p in aulas())]
        return '<div class="subs tipos" role="group" aria-label="Tipo de produto">' + "".join(
            f'<button type="button" data-cat-b="{e(c)}" aria-pressed="false">{e({"Bolsas e mochilas": "Mochilas", "Tênis": "Tênis para a escola"}.get(c, c))}</button>' for c in cs) + "</div>"
    if not url.startswith(base):
        return ""
    itens = [("Tudo", base)] + [(n, f"{base}{s}/") for n, s, c in SUBSECOES if subsecao(c)]
    out = '<nav class="subs" aria-label="Subseções">' + "".join(
        f'<a href="{u}"{" class=on aria-current=page" if u == url else ""}>{e(n)}</a>' for n, u in itens) + "</nav>"
    if url == f"{base}acessorios/":
        cs = [c for c in ACESSORIOS_CATS if any(p.get("cat") == c for p in produtos)]
        out += '<div class="subs tipos" role="group" aria-label="Tipo de acessório">' + "".join(
            f'<button type="button" data-cat-b="{e(c)}" aria-pressed="false">{e("Óculos e outros" if c == "Acessórios para bike" else c)}</button>' for c in cs) + "</div>"
    return out


def pagina(titulo, descricao, url, corpo, nicho_on="", busca=True, extra_head="", canonico=True):
    if len(titulo) > 60:  # o Google corta perto de 60 letras: melhor perder o nome do site do que o fim do título
        titulo = titulo.removesuffix(f" | {NOME}")
    nav = f'<a href="/" class="{"on" if not nicho_on else ""}">Todas</a>' + "".join(
        f'<a href="/{slug(n)}/" class="{"on" if n == nicho_on else ""}">{e(n)}</a>' for n in nichos_usados) + f'<a href="/viagens/" class="{"on" if nicho_on == "viagens" else ""}">Viagens</a><a href="/cupom/mercado-livre/" class="{"on" if nicho_on == "cupom" else ""}">Cupom Mercado Livre</a><a href="/guia/" class="{"on" if nicho_on == "guia" else ""}">Guias</a>'
    sl_, nome_, d_ = next(((a, b, c) for a, b, c, *_ in datas_ord()), (None, None, None))
    if sl_ and (d_ - HOJE_BR).days <= 40:
        i_ = nav.index("</a>") + 4
        nav = nav[:i_] + f'<a href="/datas/{sl_}/" class="{"on" if nicho_on == "data-" + sl_ else ""}">{e(nome_)}</a>' + nav[i_:]
    if VERAO_NO_AR and verao():
        i_ = nav.index("</a>") + 4
        nav = nav[:i_] + f'<a href="/verao/" class="{"on" if nicho_on == "verao" else ""}">Verão</a>' + nav[i_:]
    if AULAS_NO_AR and len(aulas()) >= 4:
        i_ = nav.index("</a>") + 4
        nav = nav[:i_] + f'<a href="/volta-as-aulas/" class="{"on" if nicho_on == "aulas" else ""}">Volta às aulas</a>' + nav[i_:]
    i_ = nav.index("</a>") + 4  # Amazon logo depois de "Todas": no celular o resto do menu fica escondido
    nav = nav[:i_] + f'<a href="/cupom/amazon/" class="{"on" if nicho_on == "amazon" else ""}">Amazon</a>' + nav[i_:]
    caixa = f'<label class="busca">{I_SEARCH}<input id="busca" type="search" placeholder="Buscar" aria-label="Buscar ofertas"></label>' if busca else ''
    return marcar_cliques(f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{TRAVELPAYOUTS}
<title>{e(titulo)}</title><meta name="msvalidate.01" content="9380DB78DC8487B758C58494EA070B9E"><meta name="description" content="{e(descricao)}">{f'<link rel="canonical" href="{SITE}{url}">' if canonico else ''}
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(descricao)}"><meta property="og:url" content="{SITE}{url}">
<link rel="icon" href="/favicon-v2.svg" type="image/svg+xml"><link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#ffd21f"><link rel="apple-touch-icon" href="/apple-touch-icon-v2.png"><meta name="apple-mobile-web-app-title" content="Vale o Cupom">{FONTES}{extra_head}
<link rel="stylesheet" href="/{CSS_ARQUIVO}"></head><body>
<header><div class="top"><a class="logo" href="/" aria-label="Vale o Cupom, página inicial">{TICKET}<b>Vale o Cupom</b></a>{caixa}<a class="hdr-app" href="/app/" aria-label="Instalar app">{I_PHONE}<span>Instalar app</span></a></div>
<nav class="nichos" aria-label="Nichos">{nav}</nav></header>
{corpo}
<footer><div><p>Preços, estoque e cupons podem mudar a qualquer momento. Confira sempre na página da loja antes de comprar. Ofertas conferidas pela última vez em {e(atualizado)}.</p>
<p>Somos afiliados: quando você compra pelos nossos links, podemos receber uma comissão da loja, sem custo extra para você. Como associado da Amazon, ganho com compras qualificadas. <a href="/cupom/">Cupons por loja</a> · <a href="/cupom/mercado-livre/">Cupom Mercado Livre</a>{' · <a href="/cupom/shopee/">Ofertas da Shopee</a>' if any(p["loja"] == "Shopee" for p in produtos) else ''}{' · <a href="/em-video/">Ofertas em vídeo</a>' if temas_video() else ''} · <a href="/guia/">Guias de compra</a> · <a href="/datas/">Calendário de promoções</a> · <a href="/sobre/">Como conferimos</a> · <a href="{INSTA}" target="_blank" rel="noopener">Instagram</a> · <a href="{TIKTOK}" target="_blank" rel="noopener">TikTok</a> · <a href="{e(cfg.get('tele', ''))}" target="_blank" rel="noopener">Telegram</a> · <a href="/privacidade/">Política de privacidade</a> · <a href="/cookies/">Cookies</a></p></div></footer>{CK_HTML}{PWA_JS}{GA_JS}
</body></html>""")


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


def preco_html(v):
    """Preço como etiqueta de encarte: "R$" e centavos menores, número grande e estreito."""
    reais, cent = brl(v)[3:].split(",")
    return f'<span class="cifra">R$</span>{reais}<span class="cent">,{cent}</span>'


def economia(p):
    return f'<div class="eco">Economia de {brl(p["antigo"] - p["preco"])}</div>' if desconto(p) else ""


def canhoto(p, botao):
    d = desconto(p)
    de = f'<div class="de"><s>{brl(p["antigo"])}</s><span class="off">−{d}%</span></div>' if d else ""
    cup = f'<span class="cupom">{I_TICKET}{e(cupom_txt(p))}</span>' if p.get("cupom") else ""
    return f'<div class="canhoto">{de}<div class="por">{preco_html(p["preco"])}</div>{economia(p)}{cup}{botao}</div>'


FAIXAS = [("ate100", "Até R$ 100", 0, 100), ("100a500", "R$ 100 a 500", 100, 500), ("500a1500", "R$ 500 a 1.500", 500, 1500), ("1500", "Acima de R$ 1.500", 1500, 10**9)]
APPBAR = '<div class="appbar" id="app" hidden><img src="/icon-192-v2.png" alt="" width="40" height="40"><p id="app-txt"><b>Vale o Cupom no celular</b><br>Instale e abra as ofertas como um app</p><button class="btn" id="app-btn" type="button">Instalar</button><button class="x" id="app-x" type="button" aria-label="Fechar">×</button></div>'


def faixa(preco):
    return next(k for k, _, lo, hi in FAIXAS if lo <= preco < hi)


def amz_link(url):
    """Link de afiliado Amazon: sempre amazon.com.br com a tag (encurtador de terceiros é proibido)."""
    if "tag=" in url:
        return url
    return url + ("&" if "?" in url else "?") + "tag=" + AMAZON_TAG


def img_ml(url):
    """Versão menor da foto do Mercado Livre para cards (o "2X" tem 448 a 560 px; o card mostra ~165 px).
    Devolve (src, fallback): se a versão menor falhar, o onerror volta para a original."""
    url = url or ""
    menor = re.sub(r"/D_(N?Q)_NP_2X_", r"/D_\1_NP_", url)
    return menor, url


def foto_card(p, alt, pos=99, w=200, h=200):
    """<img> de card. As 4 primeiras da página carregam já (sem lazy) e as 2 primeiras com prioridade alta:
    uma delas é o maior elemento da tela no celular (LCP)."""
    src, orig = img_ml(p.get("img"))
    onerr = f' onerror="this.onerror=null;this.src=\'{e(orig)}\'"' if src != orig else ""
    carga = ' fetchpriority="high"' if pos < 2 else "" if pos < 4 else ' loading="lazy"'
    return f'<img src="{e(src)}" alt="{e(alt)}"{carga} decoding="async" width="{w}" height="{h}"{onerr}>'


SEM_FOTO = '<span class="sem-foto">' + TICKET + '<small>Foto e preço na loja</small></span>'


def _cat_card(p):
    """Linha pequena acima do título: categoria, e a loja só quando não é o Mercado Livre."""
    cat = e(p.get("cat") or p["nicho"])
    return f'{e(p["loja"])} · {cat}' if p["loja"] != "Mercado Livre" else cat


def marca_sp(p):
    """No lugar da foto (a Amazon não deixa usar sem a API): o nome da marca em letra grande."""
    return f'<span class="marca-sp">{e(p["marca"])}</span>' if p.get("marca") else SEM_FOTO


def card_sp(p):
    busca = e((p["titulo"] + " " + p.get("cat", "") + " " + p["nicho"] + " " + p["loja"]).lower())
    url = f"/oferta/{e(p['slug'])}/"
    fre = f'<div class="tags"><span class="frete">{I_TRUCK}Frete grátis com Prime</span></div>' if p.get("frete") else ""
    return f"""<article class="oferta slip sp" data-b="{busca}" data-d="0" data-c="0" data-f="{1 if p.get('frete') else 0}" data-p="999999" data-x="" data-cat="{e(p.get('cat') or p['nicho'])}" data-t="{p.get('criado', 0)}" data-dest="{p.get('_ordem', 0)}">
<a class="foto" href="{url}">{marca_sp(p)}</a>
<span class="cat">{_cat_card(p)}</span><h2><a href="{url}">{e(p['titulo'])}</a></h2><p class="sp-g">{e(p.get('desc'))}</p>{fre}
<a class="btn sp-b" href="{e(amz_link(p["link"]))}" target="_blank" rel="sponsored noopener" aria-label="Ver preço na {e(p['loja'])}: {e(p['titulo'])}">Ver preço na {e(p['loja'])}</a></article>"""


TILT = [-1.2, .8, -.4, 1.1, -.9, .5]


def card(p, pos=99, foto=None):
    """Oferta como tirinha de cupom fiscal: linhas De / Desconto / Por e carimbo TEM CUPOM."""
    if not p.get("preco"):
        return card_sp(p)
    d = desconto(p)
    busca = e((p["titulo"] + " " + p.get("cat", "") + " " + p["nicho"]).lower())
    url = f"/oferta/{e(p['slug'])}/"
    num = f"ITEM {pos + 1:03d}" if pos < 99 else "OFERTA"
    stamp = '<span class="stamp">TEM<br>CUPOM</span>' if p.get("cupom") else ""
    de = (f'<div class="ln"><span>De</span><i></i><s>{brl(p["antigo"])}</s></div>'
          f'<div class="ln off"><span>Desconto {d}%</span><i></i><span>−{brl(p["antigo"] - p["preco"])}</span></div>') if d else ""
    fre = '<div class="ln fg"><span>Frete</span><i></i><span>GRÁTIS</span></div>' if p.get("frete") else ""
    loja = f'<div class="ln"><span>Loja</span><i></i><span>{e(p["loja"])}</span></div>'
    return f"""<article class="oferta slip" style="--tilt:{TILT[pos % 6] if pos < 99 else 0}deg" data-b="{busca}" data-d="{d or 0}" data-c="{1 if p.get('cupom') else 0}" data-f="{1 if p.get('frete') else 0}" data-p="{p['preco']:.2f}" data-x="{faixa(p['preco'])}" data-cat="{e(p.get('cat') or p['nicho'])}" data-t="{p.get('criado', 0)}" data-dest="{p.get('_ordem', 0)}">
<div class="sl-h"><span>{num}</span><span>{e((p.get('cat') or p['nicho']).upper())}</span></div>
<a class="foto" href="{url}">{foto_card(p, p['titulo'], pos if foto is None else foto)}{stamp}</a>
<h2><a href="{url}">{e(p['titulo'])}</a></h2>{loja}{de}
<div class="sl-p"><span class="pl">Por</span><span class="por">{preco_html(p["preco"])}</span>
<a class="go" href="{e(p["link"])}" target="_blank" rel="sponsored noopener" aria-label="Ver oferta na loja: {e(p['titulo'])}">Ver oferta{I_ARROW}</a></div>{fre}</article>"""


I_INSTA = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="2" width="20" height="20" rx="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><path d="M17.5 6.5h.01"/></svg>'
I_SEND = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M14.54 21.69a.5.5 0 0 0 .93-.03l6.5-19a.5.5 0 0 0-.63-.63l-19 6.5a.5.5 0 0 0-.03.93l7.93 3.18a2 2 0 0 1 1.12 1.11z"/><path d="m21.85 2.15-10.94 10.94"/></svg>'
ESTADO = json.loads((BASE / "estado.json").read_text(encoding="utf-8")) if (BASE / "estado.json").exists() else {}


_lid = [0]


def logo_ig(px=16):
    _lid[0] += 1
    g = f"igg{_lid[0]}"
    return (f'<svg class="lg" width="{px}" height="{px}" viewBox="0 0 24 24" aria-hidden="true"><defs><linearGradient id="{g}" x1="0" y1="1" x2="1" y2="0">'
            '<stop offset="0" stop-color="#FEDA75"/><stop offset=".28" stop-color="#FA7E1E"/><stop offset=".55" stop-color="#D62976"/><stop offset=".8" stop-color="#962FBF"/><stop offset="1" stop-color="#4F5BD5"/></linearGradient></defs>'
            f'<rect width="24" height="24" rx="6.5" fill="url(#{g})"/><rect x="5" y="5" width="14" height="14" rx="4.2" fill="none" stroke="#fff" stroke-width="1.8"/>'
            '<circle cx="12" cy="12" r="3.3" fill="none" stroke="#fff" stroke-width="1.8"/><circle cx="16.4" cy="7.6" r="1.1" fill="#fff"/></svg>')


def logo_tg(px=16):
    return (f'<svg class="lg" width="{px}" height="{px}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="12" fill="#26A5E4"/>'
            '<path fill="#fff" d="M5.4 11.7l11.6-4.5c.5-.2 1 .1.8.9l-2 9.3c-.1.7-.5.8-1.1.5l-3-2.2-1.4 1.4c-.2.2-.3.3-.6.3l.2-3.1 5.6-5.1c.2-.2 0-.3-.4-.1L8.2 13l-3-.9c-.6-.2-.6-.6.2-.9z"/></svg>')


def logo_tt(px=16):
    nota = "M12.53.02C13.84 0 15.14.01 16.44 0c.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"
    camada = lambda cor, dx: f'<path transform="translate({5.2 + dx:.1f} {5.2 + dx:.1f}) scale(.57)" fill="{cor}" d="{nota}"/>'
    return (f'<svg class="lg" width="{px}" height="{px}" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="6.5" fill="#000"/>'
            + camada("#25F4EE", -.6) + camada("#FE2C55", .6) + camada("#fff", 0) + '</svg>')


def feed_ig(n=6):
    """Últimas artes postadas no Instagram (mais recente primeiro), só as que têm miniatura."""
    pt = ESTADO.get("ig_postados", [])
    nomes = [f"{i}.jpg" for i in pt] + [x for x in ESTADO.get("ig_feed", []) if x.startswith("top5")]
    nomes += [x for x in ESTADO.get("ig_feed", []) if x not in nomes]
    nomes = [x for x in nomes if x not in ESTADO.get("ig_feed", [])] + ESTADO.get("ig_feed", [])
    vistos, out = set(), []
    for nome in reversed(nomes):
        if nome not in vistos and (BASE / "ig" / "thumb" / nome).exists():
            vistos.add(nome)
            out.append(nome)
    return out[:n]


def ultima_tele():
    ids = ESTADO.get("postados", [])
    por_id = {p["id"]: p for p in produtos}
    return next((por_id[i] for i in reversed(ids) if i in por_id), produtos[0] if produtos else None)


AVATAR = '<span class="av" aria-hidden="true">' + TICKET.replace('width="28" height="28"', 'width="24" height="24"') + '</span>'


def card_ig(n=6, compacto=False):
    fotos = feed_ig(3)
    grade = "".join(f'<a href="{e(INSTA)}" target="_blank" rel="noopener" class="ig-t"><img src="/ig/{e(x)}" alt="Post do Instagram @valeocupom" loading="lazy" width="180" height="225"></a>' for x in fotos)
    return f"""<div class="rc rc-ig{' rc-mini' if compacto else ''}"><div class="rc-head"><span class="ring ring-ig">{AVATAR}</span><div class="rc-id"><b>valeocupom</b><span>{logo_ig(14)}Instagram</span></div>
<a class="btn rc-btn btn-ig" href="{e(INSTA)}" target="_blank" rel="noopener">{logo_ig(16)}Seguir</a></div>
{f'<div class="ig-g{"" if compacto else " ig-dest"}">{grade}</div>' if len(fotos) >= 3 else ''}
{'' if compacto else '<p class="rc-bio">Duas ofertas por dia, às 10h e 19h, e o Top 5 da semana aos domingos</p>'}</div>"""


def card_tele():
    p = ultima_tele()
    if not cfg.get("tele") or not p:
        return ""
    d = _pct(p)
    preco = (f"<s>{_rs(p['antigo'])}</s> <b>{_rs(p['preco'])}</b> ({d}% OFF)" if d else f"<b>{_rs(p['preco'])}</b>")
    return f"""<div class="rc rc-tg"><div class="rc-head"><span class="ring ring-tg">{AVATAR}</span><div class="rc-id"><b>Vale o Cupom</b><span>{logo_tg(14)}Canal no Telegram</span></div>
<a class="btn rc-btn btn-tg" href="{e(cfg['tele'])}" target="_blank" rel="noopener">{logo_tg(16)}Entrar</a></div>
<div class="chat"><span class="chat-dia">Última oferta no canal</span><div class="bolha">{foto_card(p, "")}<p><b>{e(p['titulo'])}</b></p><p>{preco}</p>
{'<p>Tem cupom: ative no anúncio antes de comprar</p>' if p.get('cupom') else ''}<span class="bolha-btn">Ver oferta</span></div></div>
<p class="rc-bio">Quatro ofertas por dia, às 8h, 12h, 18h e 21h. Sem grupo, sem spam: só o canal</p></div>"""


def card_tele_mini():
    if not cfg.get("tele"):
        return ""
    return f"""<div class="rc rc-mini"><div class="rc-head"><span class="ring ring-tg">{AVATAR}</span><div class="rc-id"><b>valeocupom</b><span>{logo_tg(14)}Telegram</span></div>
<a class="btn rc-btn btn-tg" href="{e(cfg['tele'])}" target="_blank" rel="noopener">{logo_tg(16)}Entrar</a></div><p class="rc-bio" style="margin-bottom:0!important">Quatro ofertas por dia, às 8h, 12h, 18h e 21h</p></div>"""


def redes():
    fotos = feed_ig(3)
    feed = "".join(f'<a href="{e(INSTA)}" target="_blank" rel="noopener"><img src="/ig/{e(x)}" alt="Post do Instagram @valeocupom" loading="lazy" width="180" height="225"></a>' for x in fotos)
    # Logotipo e nome da rede vêm antes de tudo: o cartão tem que ser reconhecido de relance
    cab = lambda href, logo, nome, sub, cls, acao: (f'<a class="fr-h" href="{e(href)}" target="_blank" rel="noopener">{logo(48)}<span class="fr-n"><b>{nome}</b>'
                                                    f'<small>{sub}</small></span><span class="fr-go {cls}">{acao}</span></a>')
    ig = f"""<div class="fone-r fl-a">{cab(INSTA, logo_ig, "Instagram", "@valeocupom · 2 posts por dia", "go-ig", "Seguir")}
<div class="fr-feed">{feed}</div></div>""" if len(fotos) >= 3 else ""
    p = ultima_tele()
    tg = ""
    if cfg.get("tele") and p:
        d = _pct(p)
        preco = f"<s>{_rs(p['antigo'])}</s> {_rs(p['preco'])} ({d}% OFF)" if d else _rs(p["preco"])
        tg = f"""<div class="fone-r fl-b">{cab(cfg["tele"], logo_tg, "Telegram", "4 ofertas por dia", "go-tg", "Entrar")}
<div class="fr-chat"><div class="fr-msg">{foto_card(p, "")}<b>{e(p['titulo'])}</b><span>{preco}</span>{'<span class="fr-cup">Tem cupom: ative no anúncio</span>' if p.get('cupom') else ''}<a href="{e(cfg['tele'])}" target="_blank" rel="noopener">Ver no canal</a></div></div></div>"""
    # A capa é um quadro de vídeo já publicado, cortado sem preço para não envelhecer
    tt = f"""<div class="fone-r fl-c">{cab(TIKTOK, logo_tt, "TikTok", "@valeocupom", "go-tt", "Assistir")}
<a class="fr-v" href="{e(TIKTOK)}" target="_blank" rel="noopener"><span class="tt-capa"><img src="/tiktok-capa-v1.jpg" alt="Vídeo do TikTok @valeocupom" loading="lazy" width="300" height="412"><i aria-hidden="true"></i></span>
<span>Achados em vídeos curtos, para ver o produto antes de clicar</span></a></div>"""
    bt = f'<a class="rbtn" href="{e(INSTA)}" target="_blank" rel="noopener">{logo_ig(18)}Seguir no Instagram</a>'
    bt += f'<a class="rbtn" href="{e(TIKTOK)}" target="_blank" rel="noopener">{logo_tt(18)}Ver vídeos no TikTok</a>'
    if cfg.get("tele"):
        bt += f'<a class="rbtn" href="{e(cfg["tele"])}" target="_blank" rel="noopener">{logo_tg(18)}Entrar no canal do Telegram</a>'
    return f"""<section class="redes2"><div class="r2-t"><h2>A nota chega no seu celular</h2>
<p>Ofertas com o preço do dia no Instagram e no Telegram, e achados em vídeo no TikTok</p><div class="r2-b">{bt}</div></div><div class="r2-m">{ig}{tt}</div>{tg}</section>"""


def _ergometrica(p):
    t = p["titulo"].lower()
    return "ergométrica" in t or "ergometrica" in t or "spinning" in t


# Marcas de vitrine para o destaque (pedido do Marcelo em 23/12): moda/esporte famosos e cosméticos.
DESTAQUE_MARCAS = ("nike", "adidas", "puma", "mizuno", "asics", "olympikus", "fila", "under armour", "new balance",
                   "havaianas", "lacoste", "armani", "ralph lauren", "boticário", "natura", "kérastase", "kerastase",
                   "la roche", "cerave", "loreal", "l'oréal", "wella", "principia", "epidrat", "eudora", "vult")


def _destaque_ok(p):
    """Serve de destaque: cosmético/perfume (Beleza) ou marca de vitrine, nunca bicicleta ergométrica."""
    t = p["titulo"].lower()
    return not _ergometrica(p) and (p["nicho"] == "Beleza" or any(m in t for m in DESTAQUE_MARCAS))


def _destaque_fixo(ps):
    """Destaque escolhido à mão: cfg.destaque em ofertas.json = {"id": oferta, "tipo": começo do título}.
    Pedido do Marcelo (24/12): ar-condicionado fixo no topo. Se a oferta sair do ar, entra a de maior desconto do
    mesmo tipo; sem nenhuma, volta o rodízio. Para voltar ao rodízio, apague cfg.destaque."""
    fixo = cfg.get("destaque") or {}
    vale = [p for p in ps if p.get("img") and desconto(p)]
    mesmo_tipo = [p for p in vale if fixo.get("tipo") and p["titulo"].lower().startswith(fixo["tipo"].lower())]
    return next((p for p in vale if p["id"] == fixo.get("id")), None) or max(mesmo_tipo, key=desconto, default=None)


def atalhos_compra():
    itens = []
    if AULAS_NO_AR and len(aulas()) >= 4:
        itens.append(("/volta-as-aulas/", "Volta às aulas"))
    if VERAO_NO_AR and verao():
        itens.append(("/verao/", "Ofertas de verão"))
    if any(p.get("loja") == "Mercado Livre" for p in produtos):
        itens.append(("/cupom/mercado-livre/", "Cupons Mercado Livre"))
    return '<nav class="compra-atalhos" aria-label="Encontre ofertas por tema">' + "".join(f'<a href="{e(u)}">{e(t)}</a>' for u, t in itens) + '</nav>' if itens else ""


def achado(ps):
    """Topo da home: título + Achado do dia como cupom fiscal que se imprime.
    Achado = marca de vitrine ou cosmético com bom desconto."""
    # Pedido do Marcelo (23/12): o destaque é de marca conhecida (Nike, Adidas...) ou cosmético, nunca bicicleta
    # ergométrica/spinning. Sem marca com desconto, cai para qualquer oferta que não seja ergométrica.
    # Gira entre as 3 de maior desconto, um por dia, para o destaque não repetir.
    cand = ([p for p in ps if _destaque_ok(p) and desconto(p) >= 15 and p.get("img")]
            or [p for p in ps if desconto(p) and p.get("img") and not _ergometrica(p)])
    if not cand:
        return None, ""
    top = sorted(cand, key=desconto, reverse=True)[:3]
    p = _destaque_fixo(ps) or top[HOJE_BR.toordinal() % len(top)]
    d = desconto(p)
    url = f"/oferta/{e(p['slug'])}/"
    ncup = sum(1 for q in ps if q.get("cupom"))
    eco = sum(q["antigo"] - q["preco"] for q in ps if desconto(q))
    pros = [x.strip() for x in (p.get("pros") or "").split("\n") if x.strip()][:2]
    extra = f'<div class="row">{e(" · ".join(pros).upper())}</div>' if pros else ""
    rot = "CUPOM NO ANÚNCIO" if p.get("cupom") else "DESCONTO"
    return p, f"""<section class="hero"><div>
<p class="h-t" aria-hidden="true">O cupom<span>tá na nota</span></p>
<p class="lead">Cada oferta aqui foi aberta com login na loja, porque o cupom só aparece assim. Somando as {len(ps)} ofertas do site, a economia passa de <b>{brl(eco)}</b></p>
<div class="acts"><a class="btn grande" href="#lista">Ver as ofertas{I_ARROW}</a><a class="btn2 grande" href="/sobre/">Como conferimos</a></div>{atalhos_compra()}
<div class="stats"><div><b>{len(ps)}</b><span>ofertas no ar</span></div><div><b>{ncup}</b><span>com cupom</span></div><div><b>{e(dm(atualizado))}</b><span>última conferência</span></div></div></div>
<div class="rec"><div class="slot"></div><div class="paper">
<div class="p-c"><b>VALE O CUPOM</b><br>ACHADO DO DIA<br>conferido {e(dm(p.get('data')))}</div><div class="hr"></div>
<a href="{url}">001 {e(p['titulo'].upper())}</a>
<a class="p-ph" href="{url}"><img src="{e(p['img'])}" alt="{e(p['titulo'])}" fetchpriority="high" width="400" height="300"></a>
<div class="row"><span>PREÇO ANTERIOR</span><i></i><span>{brl(p['antigo'])[3:]}</span></div>
<div class="row red"><span>{rot}</span><i></i><span>−{brl(p['antigo'] - p['preco'])[3:]}</span></div>{extra}
<div class="hr"></div><div class="tot"><span>TOTAL</span><span class="v">{preco_html(p['preco'])}</span></div>
<div class="eco">VOCÊ ECONOMIZA {d}%</div>
<a class="go-big" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Ver no {e(p['loja'])}{I_ARROW}</a>
<div class="bar" aria-hidden="true"></div><div class="p-c">valeocupom.com.br</div></div></div></section>"""


def faixa_corre(ps):
    """Faixa preta que corre no alto da home com os descontos do dia (só transform)."""
    itens = " · ".join(f"{e(p['titulo'].split(',')[0])} −{desconto(p)}%" for p in ps[:14] if desconto(p))
    return f'<div class="tick" aria-hidden="true"><div>CUPONS CONFERIDOS HOJE · {itens} · CUPONS CONFERIDOS HOJE · {itens}</div></div>'


def baratas(ps, sem):
    """Faixa "Até R$ 70" (só na home): até 4 ofertas baratas com maior desconto. sem = ids já mostrados acima."""
    bs = sorted([p for p in ps if p["preco"] <= 70 and p["id"] not in sem], key=lambda p: -desconto(p))[:4]
    if len(bs) < 3:
        return ""
    return f"""<section class="baratas"><div class="b-h"><h2>Até R$ 70</h2><p>Para presente de última hora ou para completar o frete grátis</p></div>
<div class="b-g">{''.join(card(p) for p in bs)}</div></section>"""


# Vitrine em vídeo (28/12, pedido do Marcelo: vídeo e preço em todo card). Cada produto se mostra no vídeo oficial da marca,
# pelo player do YouTube, que só carrega no toque.
def _json(nome, chave):
    arq = BASE / nome
    return json.loads(arq.read_text(encoding="utf-8"))[chave] if arq.exists() else []


def temas_video():
    """videos.json: ofertas do Mercado Livre com vídeo. Preço e link vêm de ofertas.json; oferta inativa ou sem preço sai."""
    por_id = {p["id"]: p for p in produtos}
    ts = [{**t, "itens": [{**x, "p": por_id[x["oferta"]]} for x in t["itens"] if x.get("video") and x["oferta"] in por_id]} for t in _json("videos.json", "temas")]
    return [t for t in ts if t["itens"]]


def itens_amazon():
    """amazon.json: só com selo dentro do prazo. Sem a API não há preço nem foto da Amazon aqui, nunca."""
    agora = datetime.now(timezone.utc)
    return [x for x in _json("amazon.json", "itens") if x.get("video") and x.get("selo_ate") and datetime.fromisoformat(x["selo_ate"]) > agora]


def fachada(x, pos):
    v = x["video"]
    return f"""<div class="az-v"><a class="yt" data-yt="{e(v["id"])}" href="https://www.youtube.com/watch?v={e(v["id"])}" target="_blank" rel="noopener" aria-label="Assistir ao vídeo: {e(x["nome"])}"><img src="https://i.ytimg.com/vi/{e(v["id"])}/{e(v.get("capa", "sddefault"))}.jpg" alt="" width="640" height="480" {"" if pos < 2 else 'loading="lazy" '}decoding="async"><span class="play" aria-hidden="true"><svg viewBox="0 0 24 24" width="28" height="28" fill="currentColor"><path d="M8 5v14l11-7z"/></svg></span></a></div>
<p class="az-cr">Vídeo oficial {e(v["de"])}{f' ({e(v["tempo"])})' if v.get("tempo") else ""}</p>"""


def item_video(x, pos=9):
    p = x["p"]
    d, link = desconto(p), e(p["link"])
    pix = " no Pix" if (p.get("contras") or "").startswith("Preço no Pix") else ""
    de = f'<div class="az-de"><s>{brl(p["antigo"])}</s><b>−{d}%</b></div>' if d else ""
    notas = " · ".join([f"Preço{pix} visto em {dm(p.get('data'))}"] + (["frete grátis"] if p.get("frete") else []) + (["tem cupom no anúncio"] if p.get("cupom") else []))
    return f"""<article class="slip pk az az-c">{fachada(x, pos)}
<h3><a href="/oferta/{e(p["slug"])}/">{e(x["nome"])}</a></h3><p class="az-pq">{e(x["porque"])}</p>
<div class="az-p">{de}<div class="por">{preco_html(p["preco"])}</div><small>{e(notas)}</small></div>
<a class="btn az-b" href="{link}" target="_blank" rel="sponsored noopener" aria-label="Pegar oferta: {e(x["nome"])}">Pegar no {e(p["loja"])}{I_ARROW}</a></article>"""


def item_amazon(x, pos=9):
    link = e(amz_link(x["link"]))
    return f"""<article class="slip pk az az-c" data-ate="{e(x["selo_ate"])}" hidden>{fachada(x, pos)}<p class="az-s">{e(x.get("selo") or "Menor preço que achamos hoje")}</p>
<h3><a href="{link}" target="_blank" rel="sponsored noopener">{e(x["nome"])}</a></h3><p class="az-pq">{e(x["porque"])}</p>
<a class="btn az-b" href="{link}" target="_blank" rel="sponsored noopener">Ver o preço na Amazon{I_ARROW}</a></article>"""


# O site só é gerado quando algo muda: quem decide se o selo ainda vale é o relógio na hora da visita (nasce escondido).
SELO_JS = """<script>document.querySelectorAll('.amazon').forEach(function(s){var n=0;s.querySelectorAll('[data-ate]').forEach(function(c){if(Date.parse(c.dataset.ate)>Date.now()){c.hidden=false;n++}else c.remove()});if(n)s.hidden=false;else s.remove()})</script>"""


def escolha_tema(t):
    """Botões "Qual é o seu?": um toque deixa só o produto daquele perfil; tocar de novo mostra todos."""
    ps = [x["perfil"] for x in t["itens"] if x.get("perfil")]
    if not ps or not t.get("pergunta"):
        return ""
    return f"""<div class="az-q" role="group" aria-label="{e(t["pergunta"])}"><b>{e(t["pergunta"])}</b>{"".join(f'<button type="button" aria-pressed="false">{e(p)}</button>' for p in ps)}</div>"""


AZ_JS = """<script>document.querySelectorAll('.az-q').forEach(function(q){var b=[].slice.call(q.querySelectorAll('button')),l=q.parentNode.querySelectorAll('.az-c');
b.forEach(function(x,i){x.addEventListener('click',function(){var on=x.getAttribute('aria-pressed')!='true';b.forEach(function(y){y.setAttribute('aria-pressed',on&&y==x)});l.forEach(function(c,j){c.hidden=on&&j!=i})})})})</script>"""

# Um toque troca a capa pelo player; abrir outro vídeo fecha o anterior (nunca dois tocando).
YT_JS = """<script>(function(){if(window.vcYt)return;window.vcYt=1;let at=null;document.addEventListener('click',ev=>{const a=ev.target.closest('[data-yt]');if(!a||ev.ctrlKey||ev.metaKey||ev.shiftKey)return;ev.preventDefault();if(at)at.f.replaceWith(at.a);const f=document.createElement('iframe');f.src='https://www.youtube-nocookie.com/embed/'+a.dataset.yt+'?autoplay=1&rel=0&playsinline=1';f.title=a.getAttribute('aria-label');f.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';f.allowFullscreen=true;f.referrerPolicy='strict-origin-when-cross-origin';f.className='yt';a.replaceWith(f);at={a:a,f:f};f.focus()})})()</script>"""

YT_NOTA = f"""Os vídeos são dos canais das marcas no YouTube, que não têm ligação com o {NOME}, e seguem os <a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener">termos do YouTube</a>. Alguns são em inglês ou espanhol. Cor, tamanho e versão podem mudar: confira no anúncio."""


def faixa_video():
    ts = temas_video()
    na_amz = {x.get("igual_a") for x in itens_amazon()}  # mesmo produto nas duas lojas viraria comparação, que o ML proíbe
    xs = sorted((x for t in ts for x in t["itens"] if x.get("home") and x["oferta"] not in na_amz), key=lambda x: x["home"])[:6]
    if len(xs) < 3:
        return ""
    n, m = sum(len(t["itens"]) for t in ts), max(desconto(x["p"]) or 0 for x in xs)
    return f"""<section class="baratas viagens em-video"><div class="b-h"><h2>Até {m}% OFF, com vídeo</h2><p>Toque e veja o produto funcionando antes de comprar.</p></div>
<div class="pk-g">{"".join(item_video(x) for x in xs)}</div><p class="az-m"><a class="btn" href="/em-video/">Ver as {n} ofertas em vídeo</a></p><p class="az-n">{YT_NOTA}</p></section>{YT_JS}"""


def bloco_amazon(home=False):
    """Fica longe das ofertas do Mercado Livre: os termos de lá proíbem comparar com outra loja."""
    xs = itens_amazon()
    if not xs:
        return ""
    tit = "Verão na Amazon" if VERAO_NO_AR else "Bom preço hoje na Amazon"
    return f"""<section class="{"baratas viagens " if home else "az-t "}amazon" hidden><div class="b-h"><h2>{tit}</h2><p>Preço conferido hoje. Lá ele muda rápido, então esta lista sai do ar em 24 horas.</p></div>
<div class="pk-g">{"".join(item_amazon(x) for x in xs)}</div><p class="az-n">Como associado da Amazon, ganho com compras qualificadas. {"" if not home else YT_NOTA}</p></section>{SELO_JS}{YT_JS}"""


# Topo da home (pedido do Marcelo em 28/12): 1) O cupom tá na nota, 2) recordistas de desconto, 3) verão com preço campeão, 4) o resto como já era.
# As duas faixas saem sempre dos dados do dia: "campeão" e "recorde" são as maiores quedas de preço do site, nunca escolha à mão.
def campeas_verao(sem):
    vs = [p for p in verao() if desconto(p) and p["id"] not in sem]
    return sorted(vs, key=desconto, reverse=True)[:4] if VERAO_NO_AR else []


def faixa_verao(vs):
    if len(vs) < 3:
        return ""
    gc = guia_da_cat(VERAO_CATS[0])
    guia = f' <a href="/guia/{gc["slug"]}/">{e(gc["h1"])}</a>' if gc else ""
    return f"""<section class="baratas campea"><div class="b-h"><h2>Verão com preço campeão</h2><p>Os {len(vs)} maiores descontos de verão do site hoje. <a href="/verao/">Veja as {len(verao())} ofertas de verão</a>.{guia}</p></div>
<div class="b-g">{''.join(card(p, foto=i) for i, p in enumerate(vs))}</div></section>"""


def recordistas(ps, sem):
    """As 4 maiores quedas de preço do site fora das ofertas de verão, que têm a faixa delas."""
    fora = set(sem) | {p["id"] for p in verao()}
    return sorted([p for p in ps if desconto(p) and p.get("img") and p["id"] not in fora], key=desconto, reverse=True)[:4]


TROFEU = ('<svg class="trofeu" viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="#c98a12" stroke-width="5" stroke-linecap="round"><path d="M17 14H8c0 11 4 17 12 18"/><path d="M47 14h9c0 11-4 17-12 18"/></g>'
          '<path d="M16 7h32v15c0 11-6 19-16 19S16 33 16 22Z" fill="#f2b81f"/><path d="M22 12v11c0 6 2 10 5 12" fill="none" stroke="#fff3b8" stroke-width="4" stroke-linecap="round"/>'
          '<path d="M28 40h8v8h-8z" fill="#c98a12"/><path d="M20 48h24v4H20z" fill="#f2b81f"/><path d="M16 52h32v6H16z" fill="#c98a12"/></svg>')


def faixa_recordes(rs):
    if len(rs) < 3:
        return ""
    itens = "".join(f"""<div class="ouro"><p class="ouro-t">{TROFEU}<span>{i}º lugar</span><b>−{desconto(p)}%</b></p>{card(p)}</div>""" for i, p in enumerate(rs, 1))
    return f"""<section class="recordes"><div class="b-h">{TROFEU}<div><h2>Recordistas de desconto</h2><p>As maiores quedas de preço do site hoje, fora as de verão.</p></div></div>
<div class="b-g">{itens}</div></section>"""


def faixa_aulas(sem):
    """Faixa "Volta às aulas" (só na home): a primeira oferta de cada tipo, começando pela mochila. sem = ids já mostrados."""
    vs = [p for p in aulas() if p["id"] not in sem]
    escolha = [next((p for p in vs if p["cat"] == c), None) for c in AULAS_CATS]
    escolha = [p for p in escolha if p][:4]
    if not AULAS_NO_AR or len(escolha) < 3:
        return ""
    return f"""<section class="baratas"><div class="b-h"><h2>Volta às aulas</h2><p>Mochila, tênis, lancheira e material, a partir de {brl(min(p["preco"] for p in vs))}. <a href="/volta-as-aulas/">Ver as {len(vs)} ofertas para a escola</a></p></div>
<div class="b-g">{''.join(card(p) for p in escolha)}</div></section>"""


def _v_foto(ref, pos):
    f = FOTOS_V.get(ref)
    if not f:
        return ""
    return f'<span class="pk-f v-f"><img src="{e(f[0])}" alt="{e(f[4])}" width="640" height="400" loading="lazy" decoding="async"></span>'


def creditos_v(refs):
    return " · ".join(f'<a href="{e(FOTOS_V[r][1])}" target="_blank" rel="noopener">{e(FOTOS_V[r][5])}</a>: {e(FOTOS_V[r][2])}, {e(FOTOS_V[r][3])}' for r in refs if r in FOTOS_V)


def cards_viagem(origem, sem_carro=False):
    """origem ("home" ou "pagina") entra no código do clique, para a Awin mostrar de onde veio a venda."""
    return "".join(f'''<a class="slip viagem{" vfull" if ref in FOTOS_V else ""}" style="--tilt:{TILT[i % len(TILT)]}deg" href="{e(decolar_link(c, origem + "-" + ref))}" target="_blank" rel="sponsored noopener">
<span class="sl-h"><span>DECOLAR</span><span></span></span>{_v_foto(ref, i) or f'<span class="v-ico">{ico}</span>'}<h3>{e(n)}</h3><span class="v-t">{e(t)}</span><span class="v-b">{e(b)}{I_ARROW}</span></a>'''
                   for i, (n, t, b, c, ref, ico) in enumerate(v for v in viagens() if not (sem_carro and v[4] == "carros")))


def _periodo(p):
    i, v = date.fromisoformat(p["ida"]), date.fromisoformat(p["volta"])
    m = lambda d: MESES[d.month - 1][:3]
    return f"{i.day} a {v.day} de {m(v)}" if i.month == v.month else f"{i.day} de {m(i)} a {v.day} de {m(v)}"


def _reais(v):
    return f"{v:,.0f}".replace(",", ".")


def card_pacote(p, origem, pos):
    foto = p["foto"]
    par = f'<br>em até {p["parcelas"]}x sem juros' if p.get("parcelas") else ""
    de = f'<s>R$ {_reais(p["antigo"])}</s>' if p.get("antigo") and p["antigo"] > p["preco"] else ""
    ate = (date.fromisoformat(p["conferido"]) + timedelta(days=PACOTE_DIAS)).isoformat()
    dc = round(100 * (1 - p["preco"] / p["antigo"])) if p.get("antigo") and p["antigo"] > p["preco"] else 0
    return f'''<a class="slip pk" data-rank="{p["rank"]}" data-preco="{p["preco"]}" data-desc="{dc}" data-saida="{e(p.get("saida", "São Paulo"))}" style="--tilt:{TILT[pos % len(TILT)] / 2}deg" href="{e(decolar_link(p["caminho"], origem + "-" + slug(p["destino"])))}" target="_blank" rel="sponsored noopener">
<span class="pk-f"><img src="{e(foto["src"])}" alt="{e(p["destino"])}" width="640" height="400" {"" if pos < 2 and origem != "home" else 'loading="lazy" '}decoding="async"><b>{p["rank"]}º mais buscado</b></span>
<h3>{e(p["destino"])}{f'<small class="pk-pais">{e(p["pais"])}</small>' if p.get("pais") else ""}</h3><p class="pk-d"><b>{p["noites"]} noites, voo e hotel{" com café" if p.get("cafe") else ""}</b><br>{_periodo(p)}</p>
<p class="pk-h">{e(p["hotel"])}, nota {str(p["nota"]).replace(".", ",")}<br>{e(p["onde"][0].upper() + p["onde"][1:])}</p><p class="pk-v">{e(p["voo"])}</p>
<div class="pk-p" data-ate="{ate}"><div>{de}<div class="por"><span class="cifra">R$</span>{_reais(p["preco"])}</div><small>por pessoa, mais taxas{par}</small></div></div><span class="btn pk-b">Ver este pacote{I_ARROW}</span></a>'''


# Se o site ficar dias sem ser gerado, o preço vencido some no navegador do visitante
PK_JS = """<script>(function(){var h=new Date(Date.now()-108e5).toISOString().slice(0,10),v=0;document.querySelectorAll('.pk-p[data-ate]').forEach(function(x){if(x.dataset.ate<h){x.innerHTML='<b>Veja o preço de hoje na '+(x.dataset.l||'Decolar')+'</b>';if(!x.dataset.l)v=1}});if(v)document.querySelectorAll('.pk-m').forEach(function(x){x.remove()})})()</script>"""


def faixa_viagens():
    """Faixa "Viagens" (só na home): os 4 pacotes mais baratos; sem pacote conferido, os atalhos."""
    pk = sorted([p for p in pacotes() if p.get("tipo", "nacional") == "nacional"], key=lambda p: p["preco"])[:4]
    if not pk:
        return f"""<section class="baratas viagens"><div class="b-h"><h2>Viagens</h2><p>Voo, hotel, pacote e carro na Decolar. <a href="/viagens/">Ver a página de viagens</a></p></div>
<div class="v-g">{cards_viagem("home")}</div></section>"""
    return f"""<section class="baratas viagens"><div class="b-h"><h2>Praia com voo e hotel</h2><p>Saindo de São Paulo<span class="pk-m">, a partir de R$ {_reais(pk[0]["preco"])} por pessoa, mais taxas</span>. <a href="/viagens/">Ver todos os pacotes</a></p></div>
<div class="pk-g">{"".join(card_pacote(p, "home", i) for i, p in enumerate(pk))}</div>{PK_JS}</section>"""


# eSIM de viagem (27/12): Simbye, anunciante 107814 na Awin. Destinos e preços em esim.json (conferência no REVISAO.md).
# Preço sem conferência há mais de ESIM_DIAS dias some do card; o card continua, com "Veja o preço de hoje".
# Regras do programa: nada de anúncio pago em buscador e só cupom que a Simbye tenha emitido para o Marcelo.
# A Trustpilot escondeu a nota da Simbye por avaliações falsas: não citar nota nem número de avaliações dela.
SIMBYE = "https://www.awin1.com/cread.php?awinmid=107814&awinaffid=3191552"
ESIM_DIAS = 7


def esims():
    arq = BASE / "esim.json"
    return [d for d in json.loads(arq.read_text(encoding="utf-8"))["destinos"] if d.get("ativo")] if arq.exists() else []


def simbye_link(caminho, ref):
    from urllib.parse import quote
    return f"{SIMBYE}&clickref={ref}&ued={quote('https://simbye.com' + caminho, safe='')}"


def _usd(v):
    return f"{v:.2f}".replace(".", ",")


def card_esim(d, origem, pos):
    foto, ate = d["foto"], date.fromisoformat(d["conferido"]) + timedelta(days=ESIM_DIAS)
    if HOJE_BR <= ate:
        preco = f'''<div class="pk-p" data-l="Simbye" data-ate="{ate.isoformat()}"><div><div class="por"><span class="cifra">US$</span>{_usd(d["gb1"])}</div><small>1 GB por 7 dias<br>5 GB por 30 dias: US$ {_usd(d["gb5"])}</small></div></div>'''
    else:
        preco = '<div class="pk-p"><b>Veja o preço de hoje na Simbye</b></div>'
    redes_ = f"Usa as redes {e(d['redes'])}" if d.get("redes") else "Um eSIM só, sem trocar de plano a cada fronteira"
    return f'''<a class="slip pk" style="--tilt:{TILT[pos % len(TILT)] / 2}deg" href="{e(simbye_link(d["caminho"], origem + "-esim-" + slug(d["nome"])))}" target="_blank" rel="sponsored noopener">
<span class="pk-f"><img src="{e(foto["src"])}" alt="{e(foto["alt"])}" width="640" height="400" {"" if pos < 2 and origem == "esim" else 'loading="lazy" '}decoding="async"><b>eSIM de internet</b></span>
<h3>{e(d["nome"])}</h3><p>{redes_}</p>
{preco}<span class="btn pk-b">Ver planos {e(d["de"])}{I_ARROW}</span></a>'''


def faixa_esim(origem):
    """3 destinos (uma fileira) na home e na página de viagens; a lista toda fica em /viagens/esim/."""
    ds = [d for d in esims() if d.get("home")][:3]
    if len(ds) < 3:
        return ""
    return f"""<section class="baratas viagens"><div class="b-h"><h2>Vai para fora do Brasil?</h2><p>Compre a internet antes de embarcar e chegue conectado, sem trocar o seu chip. <a href="/viagens/esim/">Ver todos os destinos</a></p></div>
<div class="pk-g">{"".join(card_esim(d, origem, i) for i, d in enumerate(ds))}</div>{PK_JS}</section>"""


def esim_page():
    ds = esims()
    creditos = " · ".join(f'<a href="{e(d["foto"]["pagina"])}" target="_blank" rel="noopener">{e(d["nome"])}</a>: {e(d["foto"]["autor"])}, {e(d["foto"]["licenca"])}' for d in ds)
    corpo = f"""<main class="cheia"><section><div class="titulo"><div><h1>Internet no exterior sem trocar de chip</h1><p>O eSIM é um chip digital: você compra antes de embarcar, instala pelo Wi-Fi e liga quando pousar. O seu número do WhatsApp continua o mesmo</p></div></div>
<div class="pk-g">{"".join(card_esim(d, "esim", i) for i, d in enumerate(ds))}</div>{PK_JS}
<p class="v-n">Preços em dólar. O valor em reais depende da cotação e das taxas do seu cartão. Vai para outro país? <a href="{e(simbye_link("/pt", "esim-outros"))}" target="_blank" rel="sponsored noopener">Procure o destino na Simbye</a>.</p>
<section class="como"><div><h2>Veja se o seu celular aceita</h2><p>Digite *#06# no teclado de ligação. Se aparecer um número EID, ele tem eSIM. O aparelho também precisa estar desbloqueado</p></div>
<div><h2>Escolha pelo uso</h2><p>Mapa e mensagem gastam pouco. Vídeo e internet dividida com outro aparelho gastam muito. Nos planos ilimitados, a velocidade cai depois de 2 GB no dia</p></div>
<div><h2>Instale antes, ligue lá</h2><p>Instale em casa, no Wi-Fi. No destino, ative o roaming de dados só na linha do eSIM e deixe desligado no seu chip do Brasil</p></div></section>
<p class="v-n">Estes planos são só de internet, sem número para ligação ou SMS. Pela política da Simbye, dá para pedir reembolso total em até 30 dias se o eSIM não foi instalado nem usado. Depois de usado, só se a falha for deles ou da rede.</p>
<p class="v-n">Os links desta página são de afiliado: se você comprar na Simbye depois de clicar, podemos receber uma comissão, sem custo extra para você. A compra, o pagamento e o atendimento são feitos pela Simbye.</p>
<p class="v-n pk-c">Fotos dos destinos: Wikimedia Commons, recortadas. {creditos}</p>{redes()}</section></main>"""
    return pagina(f"eSIM internacional: internet para viagem | {NOME}", "eSIM para Argentina, Chile, Estados Unidos, Portugal e Europa: planos, preços em dólar, redes usadas e como saber se o seu celular aceita.",
                  "/viagens/esim/", corpo, "viagens", busca=False, extra_head=jsonld(migalhas([("Viagens", "/viagens/"), ("eSIM internacional", "/viagens/esim/")])))


# Travelpayouts (conta 824329, projeto Valeocupom 619277). Links gerados pelo Marcelo no painel em 28/12/2026; são
# os programas que o painel liberou para o projeto. O script Drive (TRAVELPAYOUTS, no <head>) também converte links.
TP_EXTRAS = [  # nome, texto, botão, link, loja, ícone
    ("Aluguel de carro", "Compare locadoras no aeroporto ou na cidade, no Brasil e fora", "Buscar carros", "https://economybookings.tpx.lu/4GL62MB1", "ECONOMYBOOKINGS", "carros",
     _ico('<path d="M5 11l1.5-4.5A2 2 0 0 1 8.4 5h7.2a2 2 0 0 1 1.9 1.5L19 11M5 11h14a2 2 0 0 1 2 2v4H3v-4a2 2 0 0 1 2-2zM5 17v2M19 17v2M7 14h.01M17 14h.01"/>')),
    ("Ingressos para atrações", "Museus, parques e mirantes com entrada comprada antes, sem fila na bilheteria", "Ver ingressos", "https://tiqets.tpx.lu/IQU3DmBS", "TIQETS", "tiqets",
     _ico('<path d="M3 8a2 2 0 0 0 2-2h14a2 2 0 0 0 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 0-2 2H5a2 2 0 0 0-2-2v-2a2 2 0 0 0 0-4z"/><path d="M13 6v2M13 11v2M13 16v2"/>')),
    ("Passeios e traslados", "Passeios de um dia, city tour e transporte do aeroporto ao hotel", "Ver passeios", "https://klook.tpx.lu/xjeormpL", "KLOOK", "klook",
     _ico('<circle cx="12" cy="10" r="3"/><path d="M12 21s-7-6.1-7-11a7 7 0 0 1 14 0c0 4.9-7 11-7 11z"/>'))]


def cards_extras():
    return "".join(f'''<a class="slip viagem{" vfull" if ref in FOTOS_V else ""}" style="--tilt:{TILT[i % len(TILT)]}deg" href="{e(u)}" target="_blank" rel="sponsored noopener">
<span class="sl-h"><span>{loja}</span><span></span></span>{_v_foto(ref, i) or f'<span class="v-ico">{ico}</span>'}<h3>{e(n)}</h3><span class="v-t">{e(t)}</span><span class="v-b">{e(b)}{I_ARROW}</span></a>'''
                   for i, (n, t, b, u, loja, ref, ico) in enumerate(TP_EXTRAS))


# Faixas de preço do filtro "Até quanto", por tipo de viagem
PK_FAIXAS = {"nacional": (1500, 2000, 2500), "internacional": (3000, 4000, 5000)}


def barra_pk(tipo, pk):
    saidas = sorted({p.get("saida", "São Paulo") for p in pk})
    ordem = "".join(f'<button type="button" data-ord="{o}" aria-pressed="{"true" if o == "rank" else "false"}">{n}</button>'
                    for o, n in (("rank", "Mais procurados"), ("preco", "Menor preço"), ("desc", "Maior desconto")))
    faixas = [f for f in PK_FAIXAS[tipo] if any(p["preco"] <= f for p in pk) and not all(p["preco"] <= f for p in pk)]
    teto = '<button type="button" data-ate="" aria-pressed="true">Qualquer preço</button>' + "".join(
        f'<button type="button" data-ate="{f}" aria-pressed="false">Até R$ {_reais(f)}</button>' for f in faixas)
    sai = ("".join(f'<button type="button" data-sai="{e(x)}" aria-pressed="false">{e(x)}</button>' for x in saidas)
           if len(saidas) > 1 else "")
    return (f'<div class="subs pk-bar" role="group" aria-label="Ordenar">{ordem}</div>'
            f'<div class="subs tipos pk-bar" role="group" aria-label="Até quanto por pessoa">{teto}</div>'
            + (f'<div class="subs tipos pk-bar" role="group" aria-label="Saindo de">{sai}</div>' if sai else ""))


PK_ORD_JS = """<script>(function(){document.querySelectorAll('.pk-sec').forEach(function(sec){var g=sec.querySelector('.pk-g'),cs=[].slice.call(g.children),ord='rank',ate='',sai='',vz=sec.querySelector('.pk-vazio');
function ap(){cs.slice().sort(function(a,b){var x=+a.dataset[ord],y=+b.dataset[ord];return ord=='desc'?y-x:x-y}).forEach(function(c){g.appendChild(c)});var n=0;
cs.forEach(function(c){var ok=(!ate||+c.dataset.preco<=+ate)&&(!sai||c.dataset.saida==sai);c.hidden=!ok;if(ok)n++});if(vz)vz.hidden=n>0}
sec.querySelectorAll('.pk-bar button').forEach(function(b){b.addEventListener('click',function(){var grp=b.parentNode;grp.querySelectorAll('button').forEach(function(o){o.setAttribute('aria-pressed',o===b&&!(b.dataset.sai!==undefined&&b.getAttribute('aria-pressed')=='true')?'true':'false')});
if(b.dataset.ord!==undefined)ord=b.dataset.ord;if(b.dataset.ate!==undefined)ate=b.dataset.ate;if(b.dataset.sai!==undefined)sai=b.getAttribute('aria-pressed')=='true'?b.dataset.sai:'';ap()})})})})()</script>"""


def sec_pacotes(tipo, pk, h2, sub):
    if len(pk) < 3:
        return ""
    menor = min(p["preco"] for p in pk)
    saidas = sorted({p.get("saida", "São Paulo") for p in pk})
    de = f"Saindo de {saidas[0]}" if len(saidas) == 1 else "Escolha a cidade de saída"
    return f"""<section class="pk-sec" id="{tipo}"><div class="b-h"><h2>{h2}</h2><p>{sub}. {de}<span class="pk-m">, a partir de R$ {_reais(menor)} por pessoa, mais taxas</span></p></div>
{barra_pk(tipo, pk)}<div class="pk-g">{"".join(card_pacote(p, tipo, i) for i, p in enumerate(pk))}</div>
<p class="v-n pk-vazio" hidden>Nenhum pacote nessa faixa de preço. Escolha outro valor.</p></section>"""


def viagens_page():
    pk = pacotes()
    nac = [p for p in pk if p.get("tipo", "nacional") == "nacional"]
    inter = [p for p in pk if p.get("tipo") == "internacional"]
    if len(nac) < 3:
        nac = []
    if len(inter) < 3:
        inter = []
    pk = nac + inter
    extras = f"""<section class="pk-o pk-x"><div class="b-h"><h2>Complete a viagem</h2><p>Carro, ingressos e passeios no destino, no Brasil ou fora</p></div><div class="v-g">{cards_extras()}</div></section>"""
    if pk:
        conf = min(p["conferido"] for p in pk)
        menor = min(p["preco"] for p in pk)
        atalho = '<nav class="subs" aria-label="Tipo de viagem">' + "".join(f'<a href="#{t}">{n}</a>' for t, n, l in (("nacional", "Viagens nacionais", nac), ("internacional", "Viagens internacionais", inter)) if l) + "</nav>"
        cab = f"""<h1>Pacotes de viagem com voo e hotel</h1><p>Os destinos mais buscados do Brasil e de fora<span class="pk-m">, a partir de R$ {_reais(menor)} por pessoa, mais taxas. Preços vistos em {conf[8:]}/{conf[5:7]}</span></p>{atalho}"""
        creditos = " · ".join(f'<a href="{e(p["foto"]["pagina"])}" target="_blank" rel="noopener">{e(p["destino"])}</a>: {e(p["foto"]["autor"])}, {e(p["foto"]["licenca"])}' for p in pk)
        lista_pk = (sec_pacotes("nacional", nac, "Viagens nacionais", "Praia com voo e hotel")
                    + sec_pacotes("internacional", inter, "Viagens internacionais", "América do Sul, Estados Unidos, Europa e Caribe")
                    + PK_JS + PK_ORD_JS
                    + '<p class="v-n">Preço por pessoa, em quarto para duas pessoas, sem taxas e impostos, que a Decolar mostra antes do pagamento. O valor e as vagas mudam durante o dia: vale o que aparecer lá.</p>')
        fontes = []
        if nac:
            fontes.append("No Brasil, a ordem segue o ranking de destinos mais buscados na Decolar para janeiro de 2027, divulgado em 15/12/2026; São Paulo ficou de fora por ser a cidade de saída.")
        if inter:
            fontes.append("Fora do Brasil, segue o ranking internacional da mesma pesquisa.")
        rodape = f'<p class="v-n">{" ".join(fontes)}</p><p class="v-n pk-c">Fotos dos destinos, não dos hotéis (Wikimedia Commons, recortadas). {creditos}</p>'
        titulo = "Pacotes de viagem nacionais e internacionais com voo e hotel"
        desc = f"{', '.join(p['destino'] for p in (nac[:3] + inter[:3]))} e mais: pacotes com voo e hotel saindo de São Paulo, com preço, datas e nota do hotel."
    else:
        cab = "<h1>Viagens</h1><p>Voo, hotel e pacote na Decolar, mais carro, ingressos e passeios. Os preços e a disponibilidade aparecem lá, na hora da busca</p>"
        lista_pk = rodape = ""
        titulo, desc = "Viagens: voos, hotéis, pacotes e carros", "Atalhos para buscar passagens aéreas, hotéis, pacotes, aluguel de carro, ingressos e passeios, com dicas para comparar o valor final antes de comprar."
    corpo = f"""<main class="cheia"><section><div class="titulo"><div>{cab}</div></div>
{lista_pk}<div class="b-h pk-o"><h2>Outra cidade ou outra data?</h2><p>Monte a sua viagem direto na Decolar</p></div><div class="v-g">{cards_viagem("pagina", sem_carro=True)}</div>
{extras}
{faixa_esim("viagens")}
<section class="como"><div><h2>Compare o pacote com a compra separada</h2><p>Some o voo e o hotel comprados à parte, nas mesmas datas, antes de fechar o pacote</p></div>
<div><h2>Olhe o valor final</h2><p>Confira taxas e bagagem despachada. A tarifa mais baixa pode não incluir a mala</p></div>
<div><h2>Leia a regra de cancelamento</h2><p>Ela muda de uma tarifa para outra. Veja a multa e o prazo antes de pagar</p></div></section>
<p class="v-n">Os links desta página são de afiliado: se você comprar na Decolar, Economybookings, Tiqets, Klook ou Simbye depois de clicar, podemos receber uma comissão, sem custo extra para você. A compra, o pagamento e o atendimento são feitos pela loja.</p>{rodape}<p class="v-n pk-c">Fotos dos atalhos (Wikimedia Commons, recortadas). {creditos_v([v[4] for v in viagens() if v[4] != "carros"] + [x[5] for x in TP_EXTRAS])}</p>{redes()}</section></main>"""
    return pagina(f"{titulo} | {NOME}", desc[:160], "/viagens/", corpo, "viagens", busca=False, extra_head=jsonld(migalhas([("Viagens", "/viagens/")])))


COMO = f"""<section class="como"><div><span class="n">1</span><h2>Achamos a oferta</h2><p>Todo dia procuramos cupons e descontos de verdade nos nichos do site, começando pelo que está em alta no Mercado Livre</p></div>
<div><span class="n">2</span><h2>Conferimos logados</h2><p>Abrimos cada anúncio com login na loja, porque o cupom e o preço com cupom só aparecem assim</p></div>
<div><span class="n">3</span><h2>Tiramos o que acabou</h2><p>Se a oferta perde o cupom, o desconto ou o estoque, ela sai do site. <a href="/sobre/">Como conferimos</a></p></div></section>"""


def lateral():
    s = ""
    if cfg.get("tele"):
        s += f'<a class="social" href="{e(cfg["tele"])}" target="_blank" rel="noopener"><span><i class="dot" style="background:#2a8bd6"></i>Telegram</span>{I_ARROW}</a>'
    return f"""<aside>{card_ig(3, True)}{card_tele_mini()}
<div class="box"><h2 class="box-t">Como escolhemos</h2><p>Escolhemos ofertas com cupom, desconto real ou bom preço. Conferimos o anúncio antes de publicar e dizemos se vale a pena. O preço final é sempre o da loja. <a href="/sobre/">Saiba mais</a></p></div></aside>"""


JS = """<script>
const L=document.getElementById('lista'),q=document.getElementById('busca'),cs=[...L.querySelectorAll('.oferta')],F={cat:'',x:'',c:0,f:0};
function normaliza(t){return t.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase()}
function f(){const termos=normaliza(q.value||'').trim().split(/\\s+/).filter(Boolean);let n=0;cs.forEach(c=>{const d=c.dataset,ok=termos.every(t=>normaliza(d.b).includes(t))&&(!F.cat||d.cat==F.cat)&&(!F.x||d.x==F.x)&&(!F.c||d.c=='1')&&(!F.f||d.f=='1');c.hidden=!ok;if(ok)n++});
document.getElementById('vazio').hidden=!!n;document.getElementById('n').textContent=n+(n==1?' oferta':' ofertas')}
// buscando: some com o que fica acima da lista, senão o resultado aparece milhares de px abaixo e parece que nada aconteceu
const ac=[];for(let e=L;e&&e!==document.body;e=e.parentElement)for(let s=e.previousElementSibling;s;s=s.previousElementSibling)if(!s.contains(q)&&!s.querySelector('#n,#ord,#vazio')&&!s.matches('#n,#ord,#vazio,script,style'))ac.push(s);
function bq(){const on=q.value.trim().length>1;ac.forEach(s=>s.style.display=on?'none':'');f();if(on)scrollTo(0,0)}
q.addEventListener('input',bq);q.addEventListener('keydown',e=>{if(e.key=='Enter')q.blur()});
const uq=new URLSearchParams(location.search).get('q');if(uq){q.value=uq;bq()}
document.querySelectorAll('[data-fil]').forEach(el=>el.addEventListener('change',()=>{const k=el.dataset.fil;F[k]=el.type=='checkbox'?(el.checked?1:0):el.value;f()}));
const sc=document.querySelector('select[data-fil=cat]'),tb=[...document.querySelectorAll('[data-cat-b]')];
tb.forEach(b=>b.addEventListener('click',()=>{sc.value=b.getAttribute('aria-pressed')=='true'?'':b.dataset.catB;sc.dispatchEvent(new Event('change'))}));
sc.addEventListener('change',()=>tb.forEach(b=>b.setAttribute('aria-pressed',b.dataset.catB==sc.value)));
document.getElementById('ord').addEventListener('change',e=>{const k=e.target.value,o={dest:(a,b)=>b.dataset.dest-a.dataset.dest,t:(a,b)=>b.dataset.t-a.dataset.t,d:(a,b)=>b.dataset.d-a.dataset.d,p:(a,b)=>a.dataset.p-b.dataset.p}[k];cs.sort(o).forEach(c=>L.appendChild(c))});
f();
</script>"""


def jsonld(*objs):
    return "".join('<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + "</script>" for o in objs)


def itemlist(ps):
    return {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": len(ps),
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/oferta/{p['slug']}/", "name": p["titulo"]} for i, p in enumerate(ps)]}


def migalhas(itens):
    itens = [("Início", "/")] + itens
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(itens)]}


def guias_relacionados(ps, url):
    """Links HTML para guias úteis: não dependem de filtros em JavaScript."""
    if url == "/":
        return ""
    cats = {p.get("cat") or p["nicho"] for p in ps}
    links = []
    for g in guias_conta():
        if any(p.get("cat") in g.get("cats", []) and re.search(g.get("so", ""), p["titulo"], re.I) for p in ps):
            links.append((f"/guia/{g['slug']}/", g["h1"]))
    if len(aro29()) >= 4 and "Bicicletas" in cats:
        links.append((f"/guia/{ARO29['slug']}/", "Qual bicicleta aro 29 comprar?"))
    grupos = sorted((g for g in montar_guias() if g["cat"] in cats),
                    key=lambda g: (-sum((p.get("cat") or p["nicho"]) == g["cat"] for p in ps), g["cat"]))
    if url == "/volta-as-aulas/":
        links.insert(0, (GUIA_ESCOLAR, "Quanto custa montar um kit escolar?"))
    limite = 5 if url == "/volta-as-aulas/" else 4
    links += [(f"/guia/{g['slug']}/", "Ofertas de " + lc(g["cat"])) for g in grupos]
    if not links:
        return ""
    return '<nav class="rel" aria-label="Guias relacionados">' + "".join(
        f'<a href="{e(u)}">{e(t)}</a>' for u, t in links[:limite]) + '</nav>'


def lista(ps, titulo, descricao, url, nicho="", extra_head="", aba=""):
    sps = [p for p in sem_preco if not aba and (not nicho or p["nicho"] == nicho)]
    ncup = sum(1 for p in ps if p.get("cupom"))
    sub = f"Conferidas em {e(atualizado)}{f', {ncup} com cupom' if ncup else ''}. O preço final é sempre o da loja"
    cats = []
    for p in ps + sps:
        c = p.get("cat") or p["nicho"]
        if c not in cats:
            cats.append(c)
    opt_cat = '<option value="">Todas as categorias</option>' + "".join(f'<option>{e(c)}</option>' for c in cats)
    usadas = {faixa(p["preco"]) for p in ps}
    opt_x = '<option value="">Qualquer preço</option>' + "".join(f'<option value="{k}">{r}</option>' for k, r, _, _ in FAIXAS if k in usadas)
    frete = f'<label class="chk"><input type="checkbox" data-fil="f">{I_TRUCK}Frete grátis</label>' if any(p.get("frete") for p in ps) else ""
    filtros = f"""<div class="filtros"><select data-fil="cat" aria-label="Categoria">{opt_cat}</select><select data-fil="x" aria-label="Faixa de preço">{opt_x}</select>
<label class="chk"><input type="checkbox" data-fil="c">{I_TICKET}Só com cupom</label>{frete}
<span class="n" id="n"></span><select id="ord" aria-label="Ordenar"><option value="dest">Destaques</option><option value="t">Mais recentes</option><option value="d">Maior desconto</option><option value="p">Menor preço</option></select></div>"""
    faixa_canal = f'<a class="canal" href="{e(cfg.get("tele", ""))}" target="_blank" rel="noopener"><i class="dot"></i>Siga no Telegram{I_ARROW}</a>' if cfg.get("tele") else ""
    faixa_canal = f'<div class="canais"><a href="{e(INSTA)}" target="_blank" rel="noopener">{logo_ig(18)}Instagram</a><a href="{e(TIKTOK)}" target="_blank" rel="noopener">{logo_tt(18)}TikTok</a><a href="{e(cfg.get("tele", ""))}" target="_blank" rel="noopener">{logo_tg(18)}Telegram</a></div>'
    topo, depois = "", ""
    if url == "/":
        p_ach, topo = achado(ps)
        ja = {p_ach["id"]} if p_ach else set()
        vs = campeas_verao(ja)
        rs = recordistas(ps, ja)
        ja |= {p["id"] for p in vs + rs}
        # Ordem do Marcelo (28/12). A Amazon vem antes dos recordistas enquanto a conta precisa das 3 vendas; sem selo no prazo, a faixa não existe.
        topo = topo + bloco_amazon(True) + faixa_recordes(rs) + faixa_verao(vs) + faixa_video() + faixa_aulas(ja) + baratas(ps, ja) + faixa_viagens() + faixa_esim("home")
        depois = COMO
    corpo = f"""{faixa_corre(ps) if url == "/" else ""}<main class="cheia"><section>{APPBAR}{topo}<div class="titulo"><div><h1>{e(titulo)}</h1><p>{sub}</p></div>{faixa_canal}</div>{sub_nav(url)}{guias_relacionados(ps, url)}{filtros}<div id="lista" class="grade">{''.join(card(p, i) for i, p in enumerate(ps + sps))}</div>
<p id="vazio" class="vazio" hidden>Nenhuma oferta com esses filtros</p>{redes()}{depois}</section></main>{JS}"""
    ld = [itemlist(ps + sps)]
    if url == "/":
        ld += [{"@context": "https://schema.org", "@type": "WebSite", "name": NOME, "url": SITE + "/", "inLanguage": "pt-BR", "description": SLOGAN},
               {"@context": "https://schema.org", "@type": "Organization", "name": NOME, "url": SITE + "/", "logo": SITE + "/icon-512-v2.png", "sameAs": [x for x in [cfg.get("tele"), INSTA, TIKTOK] if x]}]
    else:
        ld.append(migalhas(([(f"Ofertas de {nicho}", f"/{slug(nicho)}/")] if aba == "sub" else []) + [(titulo, url)]))
    tt = titulo
    if url == "/":
        tt = f"Cupons e ofertas de hoje: até {max(_pct(p) for p in ps)}% OFF ({MES})"
    elif aba == "cupom":  # Shopee
        tt = f"{titulo} hoje: {len(ps)} achados com até {max(_pct(p) for p in ps)}% OFF"
    elif aba == "aulas":
        tt = f"Mochila escolar e {lc(titulo)}: ofertas de hoje"
    elif aba == "verao":
        tt = "Ventilador, ar-condicionado e piscina: ofertas de verão"
    elif nicho and aba != "sub":
        tt = f"{'Cupom' if ncup else 'Ofertas'} de {lc(nicho)}: {'ofertas' if ncup else 'preços'} de {MES}"
    return pagina(f"{tt} | {NOME}", descricao[:160], url, corpo, nicho if aba == "sub" else aba or nicho, extra_head=extra_head + jsonld(*ld))


def review_sp(p):
    li = lambda t: "".join(f"<li>{e(x)}</li>" for x in (t or "").split("\n") if x.strip())
    botao = f'<a class="btn" href="{e(amz_link(p["link"]))}" target="_blank" rel="sponsored noopener">Ver preço na {e(p["loja"])}{I_ARROW}</a>'
    ld = jsonld(migalhas([(p["nicho"], f"/{slug(p['nicho'])}/"), (p["titulo"], f"/oferta/{p['slug']}/")]))
    corpo = f"""<main><article class="review"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span class="conf">{I_CHECK}escolhido {e(dm(p.get('data')))}</span></div>
<h1>{e(p['titulo'])}: vale a pena?</h1>
<div class="vitrine"><div class="img">{marca_sp(p)}</div><div class="canhoto"><div class="por sp-por">Preço, fotos e estoque na página da {e(p['loja'])}</div>{botao}</div></div>
<p>{e(p.get('desc'))}</p><div class="pc"><div><h2 class="h3">Pontos fortes</h2><ul>{li(p.get('pros'))}</ul></div>{atencao(p, li)}</div>
<p class="nota">Como associado da Amazon, ganho com compras qualificadas. O preço e o estoque são os da página da {e(p['loja'])} no momento da compra</p></article>{lateral()}</main>"""
    return pagina(f"{p['titulo']}: vale a pena? | {NOME}", f"{p['titulo']}: por que escolhemos, pontos fortes e o que observar antes de comprar na {p['loja']}."[:160],
                  f"/oferta/{p['slug']}/", corpo, p["nicho"], busca=False, extra_head=ld)


def video_page():
    ts = temas_video()
    n = sum(len(t["itens"]) for t in ts)
    temas = "".join(f"""<section class="az-t" id="{e(t["id"])}"><h2>{e(t["titulo"])}</h2><p>{e(t["gancho"])}</p>{escolha_tema(t)}
<div class="pk-g">{"".join(item_video(x, i + j) for j, x in enumerate(t["itens"]))}</div></section>""" for i, t in enumerate(ts))
    corpo = f"""<main><article class="review guia"><h1>Ofertas em vídeo</h1><p>{n} ofertas com preço conferido todo dia. Toque no vídeo para ver o produto funcionando; se gostou, o botão leva ao anúncio.</p>
{temas}<p class="nota">Você não paga nada a mais por comprar pelos nossos links. {YT_NOTA}</p></article>{lateral()}</main>{AZ_JS}{YT_JS}"""
    return pagina(f"Ofertas em vídeo de {MES}: celulares e mais | {NOME}", f"{n} ofertas de {MES} com preço conferido e o vídeo oficial da marca, para ver o produto funcionando antes de comprar.", "/em-video/", corpo, "", busca=False,
                  extra_head=jsonld(migalhas([("Ofertas em vídeo", "/em-video/")])))


def amazon_page():
    vit = "".join(f'<li><h2><a href="{e(amz_link(u))}" target="_blank" rel="sponsored noopener">{e(t)}</a></h2><p class="g-preco">{e(s)}</p></li>' for t, s, u in AMAZON_VITRINES)
    corpo = f"""<main><article class="review guia"><div class="meta"><span class="loja">Amazon</span></div>
<h1>Ofertas da Amazon em {MES}</h1><p>Atalhos para as ofertas do dia e os mais vendidos. Antes de fechar, confira quem vende e o prazo de entrega.</p>
{bloco_amazon()}<ol class="g-lista">{vit}</ol>
<p class="nota">Você não paga nada a mais por comprar pelos nossos links. Como associado da Amazon, ganho com compras qualificadas. {YT_NOTA if itens_amazon() else ""}</p></article>{lateral()}</main>"""
    return pagina(f"Ofertas da Amazon em {MES} | {NOME}", f"Ofertas do dia e mais vendidos da Amazon em {MES}, com atalhos por categoria.", "/cupom/amazon/", corpo, "amazon", busca=False,
                  extra_head=jsonld(migalhas([("Cupons", "/cupom/"), ("Amazon", "/cupom/amazon/")])))


# Vídeos de terceiros mostrados na página da oferta (pedido do Marcelo em 24/12). Entram sozinhos em toda oferta da categoria
# com a marca no título. A nota diz quais modelos o vídeo mostra, para ninguém achar que é o da oferta.
VIDEOS = [{"marca": "TCL", "cat": "Ar e ventilação", "id": "Yn0fqVNgHDA", "titulo": "Ar-condicionado TCL vale a pena?", "canal": "Gabriel Pardo Mestre",
           "nota": "O professor de refrigeração Gabriel Pardo, que instala ar-condicionado e usa TCL em casa, fala de ruído, consumo e recursos da marca. "
                   "Ele mostra as linhas T-Pro 2.0 e FreshIN; confira no anúncio quais recursos este modelo tem."}]


def video(p):
    """O vídeo só carrega do YouTube depois do clique (página leve e sem cookies antes disso)."""
    x = next((x for t in temas_video() for x in t["itens"] if x["oferta"] == p["id"]), None)
    if x:
        return f"""<section class="video"><h2 class="h3">Veja funcionando</h2>{fachada({**x, "nome": p["titulo"]}, 9)}<p class="nota">{YT_NOTA}</p></section>{YT_JS}"""
    v = next((v for v in VIDEOS if v["cat"] == p.get("cat") and re.search(rf"\b{v['marca']}\b", p["titulo"], re.I)), None)
    if not v:
        return ""
    return f"""<section class="video"><h2 class="h3">Vídeo: {e(v['titulo'])}</h2>
<a class="yt" data-yt="{v['id']}" href="https://www.youtube.com/watch?v={v['id']}" target="_blank" rel="noopener" aria-label="Assistir ao vídeo: {e(v['titulo'])}"><img src="https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg" alt="" loading="lazy" width="480" height="270"><span class="play" aria-hidden="true"><svg viewBox="0 0 24 24" width="28" height="28" fill="currentColor"><path d="M8 5v14l11-7z"/></svg></span></a>
<p>{e(v['nota'])}</p><p class="nota">Vídeo do canal {e(v['canal'])}, no YouTube. O canal não tem ligação com o {NOME}</p></section>{YT_JS}"""


def atencao(p, li):
    """Bloco "Atenção" só quando há algo a avisar (sem título solto)."""
    itens = li(p.get("contras"))
    return f'<div><h2 class="h3">Atenção</h2><ul>{itens}</ul></div>' if itens else ""


def iso_data(p):
    d = data_conferencia(p)
    return d.isoformat() if d else None


def e_bom(p):
    """Responde a busca "<produto> é bom?" só com o que está no anúncio e na nossa lista; não fingimos teste."""
    pros = p.get("pros") or ""
    nota = re.search(r"Nota (\d,\d)(?: na Shopee)?(?: com ([^\n;]*?avaliações))?", pros)
    vend = re.search(r"((?:Mais de )?[\d.,]+(?: mil)? vendidos)", pros, re.I)
    frases = []
    if nota:
        frases.append(f"Quem comprou deu nota {nota[1]} de 5" + (f", em {nota[2]}" if nota[2] else "") + ".")
    if vend:
        frases.append(f"O anúncio mostra {lc(vend[1])}.")
    grupo = sorted((q["preco"] for q in produtos if q["loja"] == p["loja"] and (q.get("cat") or q["nicho"]) == (p.get("cat") or p["nicho"])))
    if len(grupo) >= 3:
        pos = grupo.index(p["preco"]) + 1
        lugar = "a mais barata" if pos == 1 else "a mais cara" if pos == len(grupo) else f"a {pos}ª mais barata"
        frases.append(f"Das {len(grupo)} ofertas de {lc(p.get('cat') or p['nicho'])} {'da' if p['loja'] == 'Shopee' else 'do'} {p['loja']} no site hoje, é {lugar}: os preços vão de {_rs(grupo[0])} a {_rs(grupo[-1])}.")
    if not frases:
        return ""
    fonte = f" Não testamos o produto: a nota e as vendas são as do anúncio {'na' if p['loja'] == 'Shopee' else 'no'} {p['loja']}." if nota or vend else ""
    return f'<h2 class="h3">{'É bom?' if nota or vend else 'O preço está bom?'}</h2><p>{e(" ".join(frases) + fonte)}</p>'


def parecidas(p, n=4):
    """Ofertas da mesma categoria, as de preço mais próximo primeiro; completa com o mesmo nicho. Só da mesma loja:
    os termos de afiliado do Mercado Livre (item 5.3) proíbem comparar os produtos deles com os de outra loja."""
    crianca = lambda q: bool(re.search(r"infantil|infantis|escolar|criança|sapatênis inf|bebê", q["titulo"], re.I))
    outras = sorted((q for q in produtos if q["slug"] != p["slug"] and q["loja"] == p["loja"] and q["nicho"] == p["nicho"]),
                    key=lambda q: ((q.get("cat") or q["nicho"]) != (p.get("cat") or p["nicho"]), crianca(q) != crianca(p), abs(q["preco"] - p["preco"])))[:n]
    if not outras:
        return ""
    itens = "".join(f"""<a href="/oferta/{e(q['slug'])}/">{foto_card(q, "")}<b>{_rs(q['preco'])}</b><span>{e(q['titulo'])}</span><small>{" · ".join(x for x in (f"{_pct(q)}% OFF" if _pct(q) else "", "com cupom" if q.get("cupom") else "") if x)}</small></a>""" for q in outras)
    guia = next((g for g in montar_guias() if g["cat"] == (p.get("cat") or p["nicho"])), None)
    links = [f'<a href="/guia/{g_aro["slug"]}/">Bicicleta aro 29: qual comprar</a>' for g_aro in [ARO29] if p in aro29()]
    gc = guia_da_cat(p.get("cat"), p["titulo"])
    links += [f'<a href="/guia/{gc["slug"]}/">{e(gc["nome"])}</a>'] if gc else []
    links += [f'<a href="/guia/{guia["slug"]}/">Todas as ofertas de {e(lc(guia["cat"]))}</a>'] if guia else []
    return f'<div class="guia"><h2 class="g-faq">Ofertas parecidas</h2><div class="parec">{itens}</div><p class="rel">{"".join(links)}</p></div>'


def compartilhar_oferta(p):
    url = f"{SITE}/oferta/{p['slug']}/?utm_source=compartilhamento&utm_medium=referral&utm_campaign=ofertas"
    return f'''<div class="compartilhar-oferta"><button type="button" class="btn2" data-url="{e(url)}" data-titulo="{e(p['titulo'])}" id="compartilhar" hidden>Compartilhar oferta</button><span id="compartilhar-msg" role="status"></span></div><script>(function(){{
var b=document.getElementById('compartilhar'),m=document.getElementById('compartilhar-msg');
if(!navigator.share&&!navigator.clipboard)return;b.hidden=false;b.addEventListener('click',async function(){{
try{{if(navigator.share)await navigator.share({{title:b.dataset.titulo,url:b.dataset.url}});else{{await navigator.clipboard.writeText(b.dataset.url);m.textContent='Link copiado!'}}}}catch(e){{if(e.name!=='AbortError')m.textContent='Não foi possível compartilhar agora.'}}}}) }})();</script>'''


def review(p):
    li = lambda t: "".join(f"<li>{e(x)}</li>" for x in (t or "").split("\n") if x.strip())
    # O site é afiliado (não vende) e não tem avaliações próprias: marcamos a página como análise editorial
    # (Article) e não como Product/Offer, que o Google trata como loja e cobra devolução, frete, GTIN e notas.
    iso = iso_data(p)
    prod = {"@context": "https://schema.org", "@type": "Article", "headline": f"{p['titulo']}: vale a pena?",
            "description": p.get("desc", ""), "image": [p.get("img")] if p.get("img") else [], "inLanguage": "pt-BR",
            # A data do anúncio conferido é uma revisão, não a primeira publicação.
            "about": {"@type": "Thing", "name": p["titulo"]},
            "author": {"@type": "Organization", "name": NOME, "url": SITE + "/"},
            "publisher": {"@type": "Organization", "name": NOME, "logo": {"@type": "ImageObject", "url": SITE + "/icon-512-v2.png"}},
            "mainEntityOfPage": f"{SITE}/oferta/{p['slug']}/"}
    if iso:
        prod["dateModified"] = iso
    ld = jsonld(prod, migalhas([(p["nicho"], f"/{slug(p['nicho'])}/"), (p["titulo"], f"/oferta/{p['slug']}/")])) + f'<meta property="og:image" content="{e(p.get("img"))}">'
    botao = f'<a class="btn" href="{e(p["link"])}" target="_blank" rel="sponsored noopener">Ver preço na {e(p["loja"])}{I_ARROW}</a>'
    corpo = f"""<main><article class="review"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span><span class="conf">{I_CHECK}conferido {e(dm(p.get('data')))}</span></div>
<h1>{e(p['titulo'])}: vale a pena?</h1>
<div class="vitrine"><div class="img"><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}" fetchpriority="high" width="260" height="260"></div>{canhoto(p, botao)}</div><p class="nota">{'Ative o cupom no anúncio, se disponível. ' if p.get("cupom") else ''}Confira preço e frete na loja. Podemos receber comissão sem custo extra para você.</p>{compartilhar_oferta(p)}
<p>{e(p.get('desc'))}</p><div class="pc"><div><h2 class="h3">Pontos fortes</h2><ul>{li(p.get('pros'))}</ul></div>{atencao(p, li)}</div>{e_bom(p)}{video(p)}{parecidas(p)}
<p class="nota">Preço visto em {e(p.get('data'))}. Pode mudar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    _r = lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").replace(",00", "")
    _d = f"{p['titulo']} por {_r(p['preco'])}" + (" com cupom" if p.get("cupom") else "") + (f" (era {_r(p['antigo'])})" if p.get("antigo") and p["antigo"] > p["preco"] else "") + f". Preço conferido em {p.get('data','')}. Veja prós e contras."
    return pagina(f"{p['titulo']}: vale a pena? | {NOME}", _d[:160], f"/oferta/{p['slug']}/", corpo,
                  p["nicho"], busca=False, extra_head=ld)


COOKIES = """<main><article class="review"><h1>Como usamos cookies</h1>
<p>Cookie é um arquivo pequeno que o site guarda no seu navegador. O nosso serve para uma coisa: saber quais ofertas fazem mais sucesso, para trazer mais ofertas parecidas.</p>
<h3>O que fica registrado</h3><p>Usamos o Google Analytics, uma ferramenta do Google. Depois do seu OK, ela grava cookies no navegador (os que começam com _ga) e envia ao Google:</p>
<ul><li>as páginas que você abriu aqui e as ofertas em que clicou</li><li>de onde você veio, como TikTok, Instagram ou busca do Google</li><li>o tipo de aparelho e a cidade aproximada</li></ul>
<h3>O que não fazemos</h3><p>Não pedimos nem registramos seu nome, e-mail, telefone ou dados de pagamento. Não usamos esses cookies para mostrar anúncios nem para descobrir quem você é.</p>
<h3>Quem guarda os dados</h3><p>O Google trata os dados, inclusive em servidores fora do Brasil, conforme a <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">política de privacidade dele</a>.</p>
<h3>Prefere ficar de fora?</h3><p>Sem problema. Toque no botão abaixo: a contagem não liga (ou para, se já estava ligada), os cookies _ga são apagados e o site funciona igual.</p>
<p><button class="ck-t" id="ck-t" type="button">Não quero ser contado</button></p><p id="ck-m" role="status"></p>
<p>Quando você abre uma oferta, a loja pode usar os cookies dela. Isso está na nossa <a href="/privacidade/">política de privacidade</a>.</p></article>{lat}</main>"""

PRIV = """<main><article class="review"><h1>Política de privacidade</h1>
<p><b>Resumo:</b> o Vale o Cupom não pede cadastro, não tem formulários e não pede seu nome, e-mail ou telefone. Só contamos visitas com cookies depois do seu OK.</p>
<h3>Cookies e Google Analytics</h3><p>Usamos o Google Analytics para saber quais ofertas interessam mais. Ele só é carregado depois do OK no aviso de cookies. Na página <a href="/cookies/">Como usamos cookies</a> você vê o que ele registra e desliga a contagem quando quiser.</p>
<h3>Links de afiliado</h3><p>Os botões das ofertas levam para lojas parceiras (como o Mercado Livre, a Amazon, a Decolar e a Simbye) por links de afiliado. Como associado da Amazon, o Vale o Cupom ganha com compras qualificadas. Ao clicar, a loja pode gravar cookies no seu navegador para saber que a visita veio daqui e nos pagar uma comissão se você comprar. Esses cookies e qualquer dado da compra ficam com a loja, de acordo com a política de privacidade dela. Você não paga nada a mais por isso.</p>
<h3>Hospedagem</h3><p>O site é hospedado na Cloudflare, que pode registrar dados técnicos de acesso (como endereço IP e navegador) para segurança e funcionamento, conforme a política dela. Não usamos esses dados para identificar você. Para ter o total de visitas usamos também o Cloudflare Web Analytics, que não usa cookies e não rastreia visitantes individualmente.</p>
<h3>Parceiro de viagens</h3><p>O site carrega um script do Travelpayouts, programa de afiliados de viagens. Ele pode transformar links de passagens, hotéis e passeios em links de afiliado e gravar cookies para registrar a origem da visita, conforme a política de privacidade dele. Ele não nos dá acesso a dados pessoais seus.</p>\n<h3>Vídeos do YouTube</h3><p>Algumas ofertas mostram um vídeo do YouTube. A imagem de capa vem dos servidores do YouTube, e o vídeo só carrega se você clicar nele; a partir daí vale a política de privacidade do Google.</p>\n<h3>Canais de ofertas</h3><p>Se você seguir nossos canais no Telegram, Instagram ou TikTok, seus dados ficam com essas plataformas. Não temos acesso ao seu número.</p>
<h3>Mudanças</h3><p>Se um dia passarmos a coletar outro dado (por exemplo, e-mail para receber ofertas), vamos pedir seu consentimento antes e atualizar esta página.</p>
<p>Última atualização: """ + HOJE_BR.strftime("%d/%m/%Y") + """.</p></article>""" + "{lat}</main>"


I_SHARE = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/></svg>'
I_PLUS = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 12h8M12 8v8"/></svg>'
I_DOTS = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="5" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="12" cy="19" r="1"/></svg>'


I_SHIELD = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m4.5 4.5 15 15"/></svg>'
I_LOCK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
I_FEATHER = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12.67 19a2 2 0 0 0 1.42-.59l6.34-6.34a6 6 0 0 0-8.49-8.49L5.6 9.92A2 2 0 0 0 5 11.33V19z"/><path d="M16 8 2 22M17.5 15H9"/></svg>'
I_CHECKSHIELD = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>'
I_REFRESH = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg>'
I_GIFT = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>'
I_ZAP = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/></svg>'
I_BOOK = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2zM22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7z"/></svg>'
I_TABS = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 16V5a1 1 0 0 1 1-1h11"/></svg>'
I_X = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>'


def app_page():
    host = '<span class="host">valeocupom.com.br</span>'
    LOGO_AND = '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path fill="#3ddc84" d="M4.5 15.5a7.5 7.5 0 0 1 15 0z"/><path stroke="#3ddc84" stroke-width="1.4" stroke-linecap="round" d="M7.6 9.6 6 7.2M16.4 9.6 18 7.2"/><circle cx="9" cy="12.8" r=".9" fill="#fff"/><circle cx="15" cy="12.8" r=".9" fill="#fff"/></svg>'
    LOGO_MACA = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="#1f1b16" d="M12 7.6c-1.1-.9-2.4-1.3-3.7-1.1C5.6 6.9 4 9.4 4 12.6c0 4 2.6 8.4 5.1 8.4.9 0 1.6-.5 2.9-.5s2 .5 2.9.5C17.4 21 20 16.6 20 12.6c0-3.2-1.6-5.7-4.3-6.1-1.3-.2-2.6.2-3.7 1.1z"/><path fill="#5a8f3c" d="M12.3 6.9c.1-2 1.4-3.6 3.5-3.9-.1 2-1.5 3.6-3.5 3.9z"/><path stroke="#1f1b16" stroke-width="1.2" stroke-linecap="round" d="M11.9 7.4c-.1-1.2-.5-2.2-1.2-3"/></svg>'
    url_txt = "valeocupom.com.br"
    pagina_mini = '<div class="pg"><div class="pg-top"><i></i>Vale o Cupom</div><div class="pg-c"><i></i><b></b><b></b></div><div class="pg-c"><i></i><b></b><b></b></div><div class="pg-c"><i></i><b></b><b></b></div></div>'
    status = '<div class="st"><span>9:41</span><span class="st-i"><i></i><i></i><i></i></span></div>'
    def fone(tela, so):
        return f'<div class="fone {so}" aria-hidden="true"><div class="fone-tela">{status}{tela}</div></div>'
    # Android
    a1 = fone(f'<div class="ch-bar"><span class="ch-url">{I_LOCK}{url_txt}</span>{I_DOTS}</div>{pagina_mini}', "and")
    a2 = fone(f'<div class="ch-bar"><span class="ch-url">{I_LOCK}{url_txt}</span><span class="alvo-c">{I_DOTS}</span></div>{pagina_mini}<div class="menu"><span>Nova guia</span><span>Favoritos</span><span>Histórico</span><span class="hl">{I_PHONE}Instalar app</span><span>Compartilhar</span></div>', "and")
    a3 = fone(f'{pagina_mini}<div class="dlg"><img src="/icon-192-v2.png" alt="" width="36" height="36"><b>Instalar app?</b><small>Vale o Cupom<br>{url_txt}</small><div class="dlg-b"><span>Cancelar</span><span class="hl">Instalar</span></div></div>', "and")
    icones = "".join('<i></i>' for _ in range(11))
    a4 = fone(f'<div class="home">{icones}<span class="meu"><img src="/icon-192-v2.png" alt="" width="28" height="28"><small>Vale o<br>Cupom</small></span></div>', "and home-a")
    # iPhone
    sf_bar = f'<div class="sf-bar"><span class="sf-url">{I_LOCK}{url_txt}</span></div>'
    sf_tool = lambda hl: f'<div class="sf-tool"><span>‹</span><span>›</span><span class="{"alvo-c" if hl else ""}">{I_SHARE}</span><span>{I_BOOK}</span><span>{I_TABS}</span></div>'
    i1 = fone(f'{pagina_mini}{sf_bar}{sf_tool(False)}', "ios")
    i2 = fone(f'{pagina_mini}{sf_bar}{sf_tool(True)}', "ios")
    i3 = fone(f'{pagina_mini}<div class="sheet"><div class="sh-h"><img src="/icon-192-v2.png" alt="" width="24" height="24"><span>Vale o Cupom<br><small>{url_txt}</small></span></div><span>Copiar</span><span>Adicionar aos Favoritos</span><span class="hl">Adicionar à Tela de Início{I_PLUS}</span><span>Buscar na Página</span></div>', "ios")
    i4 = fone(f'<div class="add"><div class="add-h"><span>Cancelar</span><b>Tela de Início</b><span class="hl-t">Adicionar</span></div><div class="add-c"><img src="/icon-192-v2.png" alt="" width="44" height="44"><span><b>Vale o Cupom</b><small>{url_txt}</small></span></div></div>', "ios")
    def passo(n, fn, txt):
        return f'<li>{fn}<div class="pt"><span class="num">{n}</span><p>{txt}</p></div></li>'
    android = f"""<section class="so" id="android"><h2><span class="logo-so">{LOGO_AND}</span>Android<span class="tag"></span></h2><p class="sub">No Chrome, Samsung Internet ou Edge</p><ol class="fones">
{passo(1, a1, f'Abra <b>{url_txt}</b> no navegador')}
{passo(2, a2, 'Toque no menu ⋮ e em <b>Instalar app</b>. Ou use o botão <b>Instalar</b> do aviso do site')}
{passo(3, a3, 'Confirme em <b>Instalar</b>')}
{passo(4, a4, 'Pronto. O ícone aparece na tela inicial')}</ol>
<div class="appinst"><button class="btn" id="inst2" type="button" hidden>Instalar agora</button></div></section>"""
    ios = f"""<section class="so" id="ios"><h2><span class="logo-so">{LOGO_MACA}</span>iPhone<span class="tag"></span></h2><p class="sub">Pelo Safari</p><ol class="fones">
{passo(1, i1, f'Abra <b>{url_txt}</b> no Safari')}
{passo(2, i2, 'Toque em <b>Compartilhar</b>, o quadrado com a seta')}
{passo(3, i3, 'Role e toque em <b>Adicionar à Tela de Início</b>')}
{passo(4, i4, 'Toque em <b>Adicionar</b>. O ícone aparece na tela de início')}</ol></section>"""
    js = """<script>
const ios=/iphone|ipad|ipod/i.test(navigator.userAgent),and=/android/i.test(navigator.userAgent),me=ios?'ios':(and?'android':'');
if(me){const el=document.getElementById(me);el.classList.add('voce');el.querySelector('.tag').textContent='seu celular';el.parentNode.prepend(el)}
const b=document.getElementById('inst');let ev;const b2=document.getElementById('inst2');addEventListener('beforeinstallprompt',e=>{e.preventDefault();ev=e;b.hidden=false;b2.hidden=false;document.getElementById('ver').hidden=true});b.onclick=b2.onclick=async()=>{ev.prompt();await ev.userChoice;b.hidden=b2.hidden=true};
if(matchMedia('(display-mode: standalone)').matches||navigator.standalone)document.getElementById('ja').hidden=false;
</script>"""
    amostra = produtos[:3]
    mini = "".join(f"""<div class="mini">{foto_card(p, "")}<div><span class="mt">{e(p['titulo'])}</span><span class="mp">{brl(p['preco'])}{f' <i>−{desconto(p)}%</i>' if desconto(p) else ''}</span></div></div>""" for p in amostra)
    celular = f"""<div class="cel" aria-hidden="true"><div class="cel-tela"><div class="cel-top">{TICKET}<b>Vale o Cupom</b></div><div class="cel-tit">Ofertas com cupom de hoje</div>{mini}
<div class="cel-cupom">{I_TICKET}Cupom no anúncio</div></div></div>"""
    benef = [
        (I_SHIELD, "Sem rastreadores", "Não tem anúncios, contador de visitas nem cadastro. A gente não sabe quem você é e não quer saber"),
        (I_LOCK, "Nenhuma permissão", "Não pede acesso a contatos, fotos, câmera, microfone ou localização"),
        (I_FEATHER, "Quase não ocupa espaço", "Menos de 1 MB, menos que uma foto do seu celular. Nada de app pesado enchendo a memória"),
        (I_CHECKSHIELD, "Sem arquivo para baixar", "Não existe .apk nem instalador. Ele roda dentro do navegador, com a mesma proteção do Chrome ou do Safari"),
        (I_REFRESH, "Atualiza sozinho", "Ofertas novas e conferidas todo dia, sem você precisar baixar atualização"),
        (I_GIFT, "Grátis, sem login", "Não pede e-mail, telefone nem cartão. É abrir e ver as ofertas"),
        (I_ZAP, "Abre rápido", "Um toque no ícone e você cai direto nas ofertas do dia, em tela cheia"),
        (I_X, "Sai quando quiser", "Para tirar, é só segurar o ícone e remover, como qualquer app"),
    ]
    lista_b = "".join(f'<li><span class="bi">{i}</span><div><b>{t}</b><p>{d}</p></div></li>' for i, t, d in benef)
    corpo = f"""<main class="cheia app"><section>
<div class="hero"><div class="hero-txt"><span class="selo">{I_PHONE}App grátis para Android e iPhone</span>
<h1>As ofertas com cupom do dia, a um toque na tela do celular</h1>
<p class="lead">Instale o Vale o Cupom em menos de um minuto. Sem loja de aplicativos, sem cadastro e sem ocupar a memória do seu celular</p>
<div class="cta"><button class="btn grande" id="inst" type="button" hidden>Instalar o app</button><a class="btn grande" id="ver" href="#passos">Ver como instalar</a><a class="btn2 grande" href="/">Ver as ofertas</a></div>
<p id="ja" class="ja" hidden>{I_CHECK}O app já está instalado neste aparelho</p></div>{celular}</div>
<h2 class="sec">Por que instalar</h2><ul class="benef">{lista_b}</ul>
<h2 class="sec" id="passos">Como instalar</h2><div class="passos">{android}{ios}</div>
<p class="nota-app">O robô do Android é reproduzido a partir de trabalho criado e compartilhado pelo Google (licença CC BY 3.0). iPhone e Safari são marcas da Apple; o Vale o Cupom não tem ligação com Google ou Apple. O Vale o Cupom é um site que você pode instalar como app (os técnicos chamam de PWA). Os links das ofertas levam para a loja oficial, como o Mercado Livre, e lá valem as regras de privacidade da própria loja</p>
</section></main>{js}"""
    return pagina(f"Instale o app | {NOME}", "Como instalar o Vale o Cupom no Android e no iPhone, em menos de um minuto.", "/app/", corpo, busca=False)


def links_page():
    _r = lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").replace(",00", "")
    pct = lambda p: round(100 - p["preco"] / p["antigo"] * 100) if p.get("antigo") and p["antigo"] > p["preco"] else 0
    top = sorted(produtos, key=lambda p: (not p.get("cupom"), -pct(p)))[:6]
    bt = lambda href, txt, sub="", ext=False: f'<a class="lk" href="{e(href)}"' + (' target="_blank" rel="sponsored noopener"' if ext else '') + f'><span><b>{e(txt)}</b>' + (f'<small>{e(sub)}</small>' if sub else '') + f'</span>{I_ARROW}</a>'
    principais = bt("/", "Todas as ofertas de hoje", f"{len(produtos)} ofertas conferidas") + "".join(bt(f"/{slug(n)}/", n, f"{sum(1 for p in produtos if p['nicho'] == n)} ofertas") for n in nichos_usados)
    if cfg.get("tele"):
        principais += bt(cfg["tele"], "Canal no Telegram", "Ofertas novas no celular, 4 vezes por dia", True)
    principais += bt(INSTA, "Instagram @valeocupom", "2 ofertas por dia e o Top 5 da semana", True)
    principais += bt(TIKTOK, "TikTok @valeocupom", "Achados em vídeos curtos", True)
    principais += bt("/app/", "Instale o app", "Grátis, sem login, menos de 1 MB")
    ofs = "".join(bt(p["link"], p["titulo"], f"{_r(p['preco'])}" + (" com cupom" if p.get("cupom") else "") + (f" · {pct(p)}% off" if pct(p) else ""), True) for p in top)
    corpo = f"""<main class="links"><div class="lk-topo">{TICKET}<h1>Vale o Cupom</h1><p>Ofertas com cupom, conferidas todo dia</p></div>
<nav class="lk-lista">{principais}</nav><h2>Em destaque agora</h2><nav class="lk-lista">{ofs}</nav></main>"""
    return pagina(f"Links | {NOME}", "Ofertas com cupom de hoje, canal no Telegram e app do Vale o Cupom.", "/links/", corpo, busca=False)

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
MES = f"{MESES[HOJE_BR.month - 1]} de {HOJE_BR.year}"
INDEXNOW_KEY = "d5d7e1cdd5297c51802ec314560c571c"
_rs = lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").replace(",00", "")
lc = lambda t: t[:1].lower() + t[1:]
_pct = lambda p: round(100 - p["preco"] / p["antigo"] * 100) if p.get("antigo") and p["antigo"] > p["preco"] else 0


def montar_guias():
    """Um guia por categoria com 2 ou mais ofertas ativas."""
    grupos = {}
    for p in produtos:
        grupos.setdefault(p.get("cat") or p["nicho"], []).append(p)
    return [{"cat": c, "nicho": ps[0]["nicho"], "slug": slug(c), "ps": sorted(ps, key=lambda p: (not p.get("cupom"), -_pct(p), p["preco"]))}
            for c, ps in grupos.items() if len(ps) >= 2]


def faq_guia(g):
    ps, c = g["ps"], lc(g["cat"])
    barata = min(ps, key=lambda p: p["preco"])
    maior = max(ps, key=_pct)
    ncup = sum(1 for p in ps if p.get("cupom"))
    q = [(f"Qual a oferta mais barata de {c} hoje?",
          f"{barata['titulo']}, por {_rs(barata['preco'])}" + (" com cupom" if barata.get("cupom") else "") + f", conferida em {barata.get('data', '')}."),
         (f"Qual oferta de {c} tem o maior desconto?",
          f"{maior['titulo']}: {_pct(maior)}% abaixo do preço anterior, de {_rs(maior['antigo'])} por {_rs(maior['preco'])}." if _pct(maior) else f"Nenhuma oferta de {c} mostra preço anterior riscado agora."),
         (f"Quantas ofertas de {c} têm cupom?",
          f"{ncup} de {len(ps)} ofertas desta lista têm cupom de desconto." if ncup else f"Nenhuma das {len(ps)} ofertas desta lista tem cupom agora; todas têm desconto direto."),
         ("Como uso o cupom?",
          "Abra a oferta pelo botão, entre na sua conta da loja e ative o cupom no próprio anúncio antes de finalizar a compra. Alguns cupons têm valor mínimo ou limite de uso."),
         ("Os preços são garantidos?",
          "Não. Conferimos cada oferta todos os dias, mas preço, estoque e cupom mudam a qualquer hora. O valor final é sempre o que a loja mostrar.")]
    return q


# Critérios de escolha independentes do preço e do estoque. As ofertas e seus valores
# continuam vindo do banco existente; não inferimos medidas nem garantias do anúncio.
ORIENTACOES_GUIA = {
    "Bolsas e mochilas": ("Como escolher uma mochila escolar ou para notebook",
        "Para a escola, confira as dimensões dos cadernos e pastas, o peso da mochila vazia, as alças acolchoadas e o ajuste ao corpo. Para notebook, confirme a medida interna do compartimento, não apenas os litros anunciados. Se usa transporte público ou anda na chuva, confira se o tecido é resistente à água ou realmente impermeável."),
    "Lancheiras e garrafas": ("O que observar antes de comprar uma lancheira ou garrafa",
        "Confira as medidas internas da lancheira e se cabem os potes que você já usa. Prefira um modelo fácil de limpar e, se for térmico, verifique a indicação do fabricante sobre conservação da temperatura. Para garrafas escolares, confira a vedação da tampa, a capacidade e se a criança consegue abrir e fechar sozinha."),
    "Material escolar": ("Como economizar na lista de material escolar",
        "Separe primeiro os itens obrigatórios da lista da escola. Compare a quantidade de folhas, cores ou unidades do kit, e não só o valor da embalagem. Divida o preço final pela quantidade útil e inclua o frete no orçamento; comprar um kit maior só compensa quando os itens serão utilizados."),
    "Tênis": ("Como escolher um tênis para escola, caminhada ou treino",
        "Separe as opções pelo uso: para a escola, observe facilidade de calçar e regras do uniforme; para caminhada e treino, confira a indicação do modelo e a tabela de medidas do fabricante. Compare preços somente entre tamanhos e versões equivalentes, pois o desconto pode valer apenas para uma numeração."),
    "Mesa de estudo": ("O que conferir para montar a mesa de estudo",
        "Meça o espaço disponível e a profundidade necessária para cadernos e computador. Confira o limite de carga, a altura do tampo e as condições de montagem. Na iluminação, procure uma posição que não faça sombra sobre o material e verifique o tipo de alimentação da luminária."),
}


def guia_page(g):
    ps, faq = g["ps"], faq_guia(g)
    url = f"/guia/{g['slug']}/"
    ncup = sum(1 for p in ps if p.get("cupom"))
    titulo = f"{g['cat']} em promoção: {len(ps)} ofertas a partir de {_rs(min(p['preco'] for p in ps))}"
    itens = ""
    for i, p in enumerate(ps, 1):
        det = f"{_rs(p['preco'])}" + (f", era {_rs(p['antigo'])} ({_pct(p)}% off)" if _pct(p) else "") + (", com cupom" if p.get("cupom") else "") + (", frete grátis" if p.get("frete") else "")
        itens += f"""<li><h2><a href="/oferta/{e(p['slug'])}/">{i}. {e(p['titulo'])}</a></h2><p class="g-preco">{e(det)} · {e(p['loja'])} · conferido {e(dm(p.get('data')))}</p>
<p>{e(p.get('desc'))}</p><p><a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Ver oferta{I_ARROW}</a> <a class="g-rev" href="/oferta/{e(p['slug'])}/">Prós e contras</a></p></li>"""
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    criterio = ORIENTACOES_GUIA.get(g["cat"])
    orientacao = f'<h2 class="g-faq">{e(criterio[0])}</h2><p>{e(criterio[1])}</p>' if criterio else ""
    resumo = f"Separamos {len(ps)} ofertas de {lc(g['cat'])} em {g['nicho'].lower()}, conferidas em {atualizado}. {'A lista começa pelas que têm cupom' + (f' ({ncup})' if ncup > 1 else '') + ' e depois segue pelo maior desconto.' if ncup else 'A lista começa pelo maior desconto.'}"
    corpo = f"""<main><article class="review guia"><div class="meta"><span>{e(g['nicho'])}</span><span class="conf">{I_CHECK}atualizado {e(dm(atualizado))}</span></div>
<h1>{e(titulo)}</h1><p>{e(resumo)}</p>{f'<p class="rel"><a href="/guia/{gc["slug"]}/">{e(gc["nome"])}</a></p>' if (gc := guia_da_cat(g["cat"])) else ""}{f'<p class="rel"><a href="/guia/{ARO29["slug"]}/">Bicicleta aro 29: qual comprar</a></p>' if g["cat"] == "Bicicletas" and len(aro29()) >= 4 else ''}<ol class="g-lista">{itens}</ol>
{orientacao}<h2 class="g-faq">Perguntas frequentes</h2>{perguntas}
<p class="nota">Preços vistos em {e(atualizado)}. Podem mudar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    ld = jsonld(itemlist(ps), migalhas([("Guias", "/guia/"), (g["cat"], url)]),
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in faq]})
    desc = f"{len(ps)} ofertas de {lc(g['cat'])} conferidas em {atualizado}, a partir de {_rs(min(p['preco'] for p in ps))}. Compare preço, {'cupom, ' if ncup else ''}desconto e prós e contras."
    return pagina(f"{titulo} | {NOME}", desc[:160], url, corpo, g["nicho"], busca=False, extra_head=ld)


# Guia montado para a busca "melhor bicicleta aro 29 até 1000 / 1500 / custo-benefício" (sugestões do Google BR em 27/12/2026).
ARO29 = {"slug": "bicicleta-aro-29"}
ARO29_FAIXAS = [("Até R$ 1.000", 0, 1000, "Faixa de quem quer passear, ir ao trabalho e pegar estrada de terra leve."),
                ("De R$ 1.000 a R$ 2.000", 1000, 2000, "Primeira faixa com bikes para começar em trilha."),
                ("Acima de R$ 2.000", 2000, 10**9, "Para quem já pedala com frequência e vai usar as marchas e a suspensão em trilha.")]


def aro29():
    return sorted((p for p in produtos if p.get("cat") == "Bicicletas" and p["loja"] == "Mercado Livre" and re.search(r"\baro 29\b", f"{p['titulo']} {p.get('desc')}", re.I)
                   and not re.search(r"infantil|elétrica", p["titulo"], re.I)), key=lambda p: p["preco"])


def aro29_dados(p):
    """Marchas, freio e quadro tirados do texto conferido da oferta. O que não está lá fica "ver anúncio"."""
    t = " ".join(p.get(k) or "" for k in ("titulo", "desc", "pros", "contras"))
    m = re.search(r"(\d+) (?:marchas|velocidades)|\b(\d+)v\b", t)
    freio = "hidráulico" if re.search(r"freio[^.;]{0,20}hidráulico", t, re.I) else "a disco" if re.search("freio a disco", t, re.I) else "ver anúncio"
    q = re.search(r"(?:quadro|tamanho)(?: tamanho)? (\d{2}|[PMG]\b)", t, re.I)
    return (m[1] or m[2]) if m else "ver anúncio", freio, q[1] if q else "ver anúncio"


def aro29_page():
    ps = aro29()
    blocos = ""
    for rot, lo, hi, txt in ARO29_FAIXAS:
        grupo = [p for p in ps if lo <= p["preco"] < hi]
        if not grupo:
            continue
        hid = [p for p in grupo if aro29_dados(p)[1] == "hidráulico"]
        esc = (hid or grupo)[0]
        motivo = "é a mais barata da faixa com freio hidráulico" if hid else "é a mais barata da faixa"
        lin = "".join(f"""<tr><td><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a></td><td><b>{_rs(p['preco'])}</b>{" com cupom" if p.get("cupom") and "à parte" not in (p.get("contras") or "") else ""}</td>{"".join(f"<td>{e(x)}</td>" for x in aro29_dados(p))}</tr>""" for p in grupo)
        blocos += f"""<h2 class="g-faq">{rot}</h2><p>{txt}</p>
<div class="escolha"><a href="/oferta/{e(esc['slug'])}/">{foto_card(esc, esc["titulo"])}</a><div><p class="val">{_rs(esc['preco'])}</p><p>Nossa escolha: <a href="/oferta/{e(esc['slug'])}/">{e(esc['titulo'])}</a>, porque {motivo}.</p><a class="btn" href="{e(esc['link'])}" target="_blank" rel="sponsored noopener">Ver oferta{I_ARROW}</a></div></div>
<div class="tab"><table><thead><tr><th>Modelo</th><th>Preço</th><th>Marchas</th><th>Freio</th><th>Quadro</th></tr></thead><tbody>{lin}</tbody></table></div>"""
    faq = [("Freio a disco mecânico ou hidráulico?", "O hidráulico pede menos força na mão e freia com mais controle em descida e na chuva. O mecânico é mais barato e mais simples de regular em casa."),
           ("Mais marchas é melhor?", "Nem sempre. Bikes de 21 e 24 marchas usam três coroas na frente. As de 9 a 12 velocidades costumam usar uma coroa só: menos peças, menos regulagem e troca mais simples."),
           ("Qual tamanho de quadro escolher?", "Depende da sua altura, e a medida muda de marca para marca. Confira a tabela do anúncio antes de comprar: quadro errado é o motivo mais chato de devolução."),
           ("A bicicleta chega montada?", "Em geral vem parcialmente montada, em caixa. Conte com uma revisão em bicicletaria e leia no anúncio o que falta montar.")]
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    url = f"/guia/{ARO29['slug']}/"
    corpo = f"""<main><article class="review guia"><div class="meta"><span>Bicicletas</span><span class="conf">{I_CHECK}atualizado {e(dm(atualizado))}</span></div>
<h1>Bicicleta aro 29: qual comprar em cada faixa de preço</h1><p>São {len(ps)} modelos lado a lado, de {_rs(ps[0]['preco'])} a {_rs(ps[-1]['preco'])}, com preço conferido em {e(atualizado)}. Não testamos as bikes: comparamos preço, freio, marchas e quadro informados nos anúncios.</p>
{blocos}<h2 class="g-faq">Antes de comprar</h2>{perguntas}
<p class="rel"><a href="/guia/bicicletas/">Todas as ofertas de bicicletas</a><a href="/{slug(BIKE)}/acessorios/">Acessórios de bike</a></p>
<p class="nota">Preços vistos em {e(atualizado)}. Podem mudar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    return pagina(f"Melhor bicicleta aro 29 até R$ 1.000, R$ 2.000 e acima | {NOME}", f"{len(ps)} bicicletas aro 29 comparadas por preço, freio, marchas e quadro, a partir de {_rs(ps[0]['preco'])}. Preços conferidos em {atualizado}.",
                  url, corpo, BIKE, busca=False, extra_head=jsonld(itemlist(ps), migalhas([("Guias", "/guia/"), ("Bicicleta aro 29", url)])))


# Guias com conta (série pedida pelo Marcelo em 27/12): um arquivo em guias/*.json por guia, publicado em /guia/<slug>/ e listado
# no alto de /guia/. As listas automáticas por categoria continuam no mesmo endereço, logo abaixo.
# calc.itens: "kwh_h" (consumo por hora), "kwh_ano" (etiqueta do ar-condicionado, 2.080 h) ou "kwh_mes" (aparelho sempre ligado,
# como geladeira: as horas não mudam a conta). "max_w" é opcional e desenha até onde o gasto pode ir.
HORAS_ANO_AR = 2080


def guias_conta():
    gs = [json.loads(a.read_text(encoding="utf-8")) for a in (BASE / "guias").glob("*.json")]
    return sorted(gs, key=lambda g: (g["data"], g["slug"]), reverse=True)


def guia_da_cat(cat, titulo=None):
    """Guia com conta mais novo que fala dessa categoria. Com o título da oferta, respeita o "so" do guia (regex):
    o guia de geladeira não aparece na página de uma air fryer."""
    return next((g for g in guias_conta() if cat in g.get("cats", []) and (titulo is None or re.search(g.get("so", ""), titulo, re.I))), None)


def _kwh_h(x):
    return x["kwh_h"] if "kwh_h" in x else x["kwh_ano"] / HORAS_ANO_AR if "kwh_ano" in x else 0


def calc_html(c):
    h, k = c["horas"], c["kwh"]
    linhas = [(x, (x["kwh_mes"] if "kwh_mes" in x else _kwh_h(x) * h * 30) * k, x.get("max_w", 0) / 1000 * h * 30 * k) for x in c["itens"]]
    topo = max(max(v, m) for _, v, m in linhas)
    r = lambda v: "R$ " + f"{v:,.0f}".replace(",", ".")
    li = "".join(f"""<li class="{e(x["tipo"])}" data-h="{_kwh_h(x):.5f}" data-mes="{x.get("kwh_mes", 0)}" data-max="{x.get("max_w", 0)}"><p><span>{e(x["nome"])}</span><b><span class="v">{r(v)}</span>{f'<small>até <span class="x">{r(m)}</span></small>' if m else ""}</b></p><span class="cbar" aria-hidden="true"><i class="m" style="width:{m / topo * 100:.1f}%"></i><i class="g" style="width:{v / topo * 100:.1f}%"></i></span></li>""" for x, v, m in linhas)
    horas = "" if all("kwh_mes" in x for x in c["itens"]) else f"""<label>Horas por dia: <output id="c-ho">{h}</output><input id="c-h" type="range" min="1" max="24" value="{h}"></label>"""
    maxi = f'<span><i class="m"></i>{e(c["legenda"][1])}</span>' if any(m for *_, m in linhas) else ""
    vento = f'<span><i class="v"></i>{e(c.get("preta", "Ventilador"))}</span>' if any(x["tipo"] == "vento" for x in c["itens"]) else ""
    return f"""<h2 class="g-faq">{e(c["titulo"])}</h2><p>{e(c["intro"])}</p><div class="calc"><div class="calc-c">{horas}<label>Preço do kWh (R$)<input id="c-k" type="text" inputmode="decimal" autocomplete="off" value="{f"{k:.2f}".replace(".", ",")}"></label></div>
<p class="leg">{vento}<span><i class="g"></i>{e(c["legenda"][0])}</span>{maxi}</p><ul id="c-l" aria-live="polite">{li}</ul><p class="nota">Valores por mês de 30 dias. {e(c.get("nota", ""))}</p></div>
<script>(function(){{var h=document.getElementById('c-h'),k=document.getElementById('c-k'),L=[].slice.call(document.querySelectorAll('#c-l li')),r=function(v){{return 'R$ '+Math.round(v).toLocaleString('pt-BR')}};
function f(){{var p=parseFloat(k.value.replace(',','.')),n=h?+h.value:0;if(!(p>0&&p<10))return;if(h)document.getElementById('c-ho').textContent=n;
var a=L.map(function(l){{var d=l.dataset;return[(+d.mes||d.h*n*30)*p,d.max/1000*n*30*p]}}),t=Math.max.apply(0,a.map(function(x){{return Math.max(x[0],x[1])}}));
L.forEach(function(l,i){{l.querySelector('.v').textContent=r(a[i][0]);var x=l.querySelector('.x');if(x)x.textContent=r(a[i][1]);l.querySelector('.g').style.width=a[i][0]/t*100+'%';l.querySelector('.m').style.width=a[i][1]/t*100+'%'}})}}
if(h)h.addEventListener('input',f);k.addEventListener('input',f)}})();</script>"""


def calc_peso_html(c):
    """Peso da mochila: 10% do peso da criança, menos a mochila vazia e a água, é o que sobra para o material."""
    br = lambda v: f"{v:g}".replace(".", ",")
    ops = "".join(f'<option value="{p}"{" selected" if int(i) == c["idade"] else ""}>{i} anos</option>' for i, p in c["pesos"].items())
    campo = lambda i, t, v: f'<label>{t}<input id="{i}" type="text" inputmode="decimal" autocomplete="off" value="{v}"></label>'
    return f"""<h2 class="g-faq">{e(c["titulo"])}</h2><p>{e(c["intro"])}</p><div class="calc"><div class="calc-c"><label>Idade<select id="p-i">{ops}</select></label>{campo("p-p", "Peso da criança (kg)", c["pesos"][str(c["idade"])])}{campo("p-m", "Mochila vazia (kg)", br(c["mochila"]))}{campo("p-a", "Água (ml)", c["agua"])}</div>
<p class="p-res" id="p-r" aria-live="polite"></p><span class="p-bar" aria-hidden="true"><i class="k"></i><i class="a"></i><i class="s"></i></span>
<p class="leg p-leg"><span><i class="k"></i>Mochila vazia</span><span><i class="a"></i>Água</span><span><i class="s"></i>Sobra para o material</span></p><p class="nota">{e(c["nota"])}</p></div>
<script>(function(){{var $=function(i){{return document.getElementById(i)}},n=function(i){{return parseFloat($(i).value.replace(',','.'))}},k=function(v){{return v.toLocaleString('pt-BR',{{minimumFractionDigits:1,maximumFractionDigits:1}})+' kg'}};
function f(){{var p=n('p-p'),m=n('p-m'),a=n('p-a')/1000;if(!(p>=10&&p<=150&&m>=0&&m<15&&a>=0&&a<5))return;var l=Math.round(p*10)/100,s=l-m-a,t=Math.max(l,m+a);
$('p-r').textContent=s>=.05?'Limite de '+k(l)+'. Sobra '+k(s)+' para livros, cadernos e lanche.':'Limite de '+k(l)+'. Só a mochila e a água já ocupam tudo.';
[m,a,Math.max(s,0)].forEach(function(v,i){{document.querySelectorAll('.p-bar i')[i].style.width=v/t*100+'%'}})}}
$('p-i').addEventListener('change',function(){{$('p-p').value=this.value;f()}});['p-p','p-m','p-a'].forEach(function(i){{$(i).addEventListener('input',f)}});f()}})();</script>"""


def _recibo_foto(x):
    return f'<img src="/{e(x["foto"])}" alt="" width="64" height="80">' if x.get("foto") else ""


def guia_conta_page(g):
    url = f"/guia/{g['slug']}/"
    rc = g["recibo"]
    un = rc.get("un")  # sem "un", os valores são em reais
    fx = lambda a, b: (f"{a} {un}" if un else f"R$ {a}") if a == b else f"{a} a {b} {un}" if un else f"R$ {a} a {b}"
    recibo = f"""<div class="conta"><p class="conta-t">{e(rc["titulo"])}</p><dl>{"".join(f'<div{" class=cf" if x.get("foto") else ""}><dt>{_recibo_foto(x)}{e(x["nome"])}<small>{e(x["nota"])}</small></dt><dd>{fx(*x["faixa"])}</dd></div>' for x in rc["itens"])}</dl><p class="pe">{e(rc["pe"])}</p></div>"""
    textos = "".join(f'<h2 class="g-faq">{e(t["h2"])}</h2>' + "".join(f"<p>{x}</p>" for x in t.get("p", []))
                     + (f'<ul class="guia-l">{"".join(f"<li>{e(x)}</li>" for x in t["lista"])}</ul>' if t.get("lista") else "") for t in g["textos"])
    of, blocos, usadas = g["ofertas"], "", []
    for gr in of["grupos"]:
        ps = sorted((p for p in produtos if p.get("cat") in g["cats"] and re.search(gr["inclui"], p["titulo"], re.I)), key=lambda p: p["preco"])[:gr["max"]]
        if ps:
            usadas += ps
            blocos += f"<h3>{e(gr['nome'])}</h3>" + "".join(f"""<div class="escolha"><a href="/oferta/{e(p['slug'])}/">{foto_card(p, p["titulo"])}</a><div><p class="val">{_rs(p['preco'])}</p><p><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a>{f" ({_pct(p)}% OFF)" if _pct(p) else ""}{", com cupom" if p.get("cupom") else ""}</p>{f'<p class="gas">{e(of["consumo"][p["id"]])}</p>' if p["id"] in of["consumo"] else ""}<a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Ver oferta{I_ARROW}</a></div></div>""" for p in ps)
    ofertas = f'<h2 class="g-faq" id="ofertas">{e(of["titulo"])}</h2><p>{e(of["intro"])}</p>{blocos}' if blocos else ""
    verao_ = '<a href="/verao/">Todas as ofertas de verão</a>' if VERAO_NO_AR and verao() and set(g["cats"]) & set(VERAO_CATS) else ""
    listas = "".join(f'<a href="/guia/{x["slug"]}/">Todas as ofertas de {e(lc(x["cat"]))}</a>' for x in montar_guias() if x["cat"] in g["cats"])
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in g["faq"])
    fontes = "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(t)}</a></li>' for t, u in g["fontes"])
    dia = "/".join(reversed(g["data"].split("-")))
    corpo = f"""<main><article class="review guia"><div class="meta"><span>Guias</span><span class="conf">{I_CHECK}publicado {dia}</span></div>
<h1>{e(g["h1"])}</h1><p>{g["resposta"]}</p>{recibo}{f'<p><a class="btn" href="#ofertas">{"Ver ofertas" if len(usadas) > 1 else "Ver oferta"} de hoje</a></p>' if blocos else ""}{(calc_peso_html if g["calc"].get("tipo") == "peso" else calc_html)(g["calc"])}{textos}{ofertas}<p class="rel">{verao_}{listas}</p>
<h2 class="g-faq">Perguntas frequentes</h2>{perguntas}<h2 class="g-faq">Como fizemos a conta</h2><p>{e(g["como"])}</p><ul class="guia-l">{fontes}</ul>
<p class="nota">Preços das ofertas vistos em {e(atualizado)}. Podem mudar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    org = {"@type": "Organization", "name": NOME, "url": SITE + "/"}
    ld = jsonld({"@context": "https://schema.org", "@type": "Article", "headline": g["h1"], "description": g["descricao"], "image": [f"{SITE}/{g['imagem']}"], "inLanguage": "pt-BR",
                 "datePublished": g["data"], "dateModified": max([g.get("revisado", g["data"])] + [d for p in usadas if (d := iso_data(p))]), "author": org, "publisher": org, "mainEntityOfPage": SITE + url},
                migalhas([("Guias", "/guia/"), (g["nome"], url)]),
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in g["faq"]]},
                *([itemlist(usadas)] if usadas else [])) + f'<meta property="og:image" content="{SITE}/{g["imagem"]}"><meta name="twitter:card" content="summary_large_image">'
    return pagina(f"{g['title']} | {NOME}", g["descricao"][:160], url, corpo, "guia", busca=False, extra_head=ld)


GUIA_ESCOLAR = "/guia/quanto-custa-kit-escolar/"
GUIA_ESCOLAR_PUBLICADO = "2026-12-31"
ESCOLAR_TIPOS = (
    ("Mochila escolar", "Bolsas e mochilas", r"\bmochila escolar\b"),
    ("Lancheira", "Lancheiras e garrafas", r"\blancheira\b"),
    ("Caderno", "Material escolar", r"\bcadernos?\b"),
    ("Lápis de cor", "Material escolar", r"\blápis de cor\b"),
    ("Tênis infantil (opcional)", "Tênis", r"\b(?:tênis infantil|sapatênis infantil)\b"),
)


def itens_kit_escolar(ps=None, hoje=None):
    """Uma oferta por item, da mesma loja, sem supor preço que não consta do catálogo."""
    hoje = hoje or HOJE_BR
    ps = aulas() if ps is None else ps
    def em_dia(p):
        d = iso_data(p)
        return bool(d and 0 <= (hoje - date.fromisoformat(d)).days <= 2)
    ativos = [p for p in ps if p.get("loja") == "Mercado Livre" and p.get("ativo", True)
              and not p.get("conferir") and (p.get("preco") or 0) > 0 and em_dia(p)]
    return [(rotulo, min((p for p in ativos if p.get("cat") == cat and re.search(rx, p["titulo"], re.I)),
                          key=lambda p: (p["preco"], p["slug"]), default=None)) for rotulo, cat, rx in ESCOLAR_TIPOS]


def total_kit(itens):
    """Soma em centavos; não anuncia total se faltou um componente."""
    return sum(round(p["preco"] * 100) for _, p in itens) / 100 if itens and all(p for _, p in itens) else None


def guia_escolar_page():
    itens = itens_kit_escolar()
    basico, completo = total_kit(itens[:4]), total_kit(itens)
    if basico is not None:
        resumo = f"Na nossa amostra de ofertas do Mercado Livre, a soma de uma mochila escolar, uma lancheira, um caderno e uma caixa de lápis de cor fica em {brl(basico)} (um anúncio por item, antes do frete)."
        if completo is not None:
            resumo += f" Com um tênis infantil, a soma fica em {brl(completo)}."
    else:
        resumo = "Não temos todos os quatro componentes com preço conferido recentemente. Por isso, não mostramos um total incompleto."
    linhas = "".join(f'<li><h3>{e(rotulo)}</h3><p><a href="/oferta/{e(p["slug"])}/">{e(p["titulo"])}</a></p><p class="g-preco">{brl(p["preco"])} · {e(p["loja"])} · conferido {e(p["data"])}{" · com cupom" if p.get("cupom") else ""}</p></li>' if p else f'<li><h3>{e(rotulo)}</h3><p class="g-preco">Sem oferta com preço confirmado nos últimos dois dias.</p></li>' for rotulo, p in itens)
    voltar = '<p><a class="btn" href="/volta-as-aulas/">Ver todas as ofertas de volta às aulas</a></p>' if AULAS_NO_AR and len(aulas()) >= 4 else '<p><a class="btn" href="/">Ver ofertas atuais</a></p>'
    corpo = f'''<main><article class="review guia"><h1>Quanto custa montar um kit escolar básico?</h1><p>{e(resumo)}</p>
<h2 class="g-faq">Orçamento por item: preços que encontramos</h2><ul class="g-lista">{linhas}</ul>{voltar}
<h2 class="g-faq">Como calculamos</h2><p>Selecionamos o menor preço entre as ofertas ativas do nosso próprio catálogo do Mercado Livre que correspondem aos cinco tipos acima. Só usamos preços conferidos nos últimos dois dias e sem pendência de revisão. A soma considera um anúncio de cada tipo, sem frete, sem garantia de estoque e sem combinar cupons que talvez não possam ser usados juntos. Não é uma pesquisa de todas as lojas nem uma lista completa de material escolar.</p>
<h2 class="g-faq">Como adaptar o orçamento à lista da escola</h2><ol><li>Confirme as quantidades e especificações solicitadas antes de escolher marcas ou comprar kits.</li><li>Para cadernos e lápis, compare a quantidade de folhas ou cores; vá além do preço da embalagem.</li><li>Verifique o tamanho e o ajuste da mochila e a numeração do tênis na loja.</li><li>Some o frete e confira o preço final com os cupons ativados no carrinho. Se já tiver mochila ou lancheira em bom estado, subtraia esse gasto.</li></ol>
<p>Veja também nossos <a href="/guia/">guias de compra</a> e <a href="/sobre/">como conferimos os preços</a>. Podemos receber comissão por compras feitas pelos nossos links, sem custo extra para o comprador.</p></article>{lateral()}</main>'''
    datas = [iso_data(p) for _, p in itens if p]
    org = {"@type": "Organization", "name": NOME, "url": SITE + "/"}
    descricao = "Veja quanto custa montar um kit escolar básico com mochila, lancheira, caderno e lápis de cor. Soma de ofertas conferidas e critérios para economizar."
    ld = jsonld({"@context": "https://schema.org", "@type": "Article", "headline": "Quanto custa montar um kit escolar básico?", "description": descricao, "datePublished": GUIA_ESCOLAR_PUBLICADO, "dateModified": max([GUIA_ESCOLAR_PUBLICADO] + datas), "author": org, "publisher": org, "inLanguage": "pt-BR", "mainEntityOfPage": SITE + GUIA_ESCOLAR}, migalhas([("Guias", "/guia/"), ("Kit escolar", GUIA_ESCOLAR)]))
    return pagina(f"Quanto custa um kit escolar básico? | {NOME}", descricao, GUIA_ESCOLAR, corpo, "guia", busca=False, extra_head=ld)


def guias_index(gs):
    itens = "".join(f'<li><h2><a href="/guia/{g["slug"]}/">{e(g["cat"])} em promoção</a></h2><p class="g-preco">{len(g["ps"])} ofertas · a partir de {_rs(min(p["preco"] for p in g["ps"]))} · {e(g["nicho"])}</p></li>' for g in gs)
    contas = "".join(f'<li><h2><a href="/guia/{g["slug"]}/">{e(g["h1"])}</a></h2><p>{e(g["chamada"])}</p></li>' for g in guias_conta())
    contas = f'<p>Antes de comprar, a conta que ajuda a decidir.</p><ol class="g-lista"><li><h2><a href="{GUIA_ESCOLAR}">Quanto custa um kit escolar básico?</a></h2><p>Some quatro itens essenciais com preços do nosso catálogo.</p></li>{contas}</ol>'
    corpo = f"""<main><article class="review guia"><h1>Guias de compra</h1>{contas}<h2 class="g-faq">Listas por categoria</h2><p>Atualizadas todos os dias com as ofertas conferidas do site.</p><ol class="g-lista">{f'<li><h2><a href="/guia/{ARO29["slug"]}/">Bicicleta aro 29: qual comprar</a></h2><p class="g-preco">{len(aro29())} modelos lado a lado, por faixa de preço</p></li>' if len(aro29()) >= 4 else ''}{itens}</ol></article>{lateral()}</main>"""
    return pagina(f"Guias de compra | {NOME}", f"Guias de compra por categoria com as ofertas e cupons conferidos em {atualizado}.", "/guia/", corpo, "guia", busca=False,
                  extra_head=jsonld(migalhas([("Guias", "/guia/")])))


def llms_txt(gs):
    linhas = [f"# {NOME}", "", f"> Site brasileiro de ofertas com cupom de desconto, conferidas todos os dias. Nichos: {', '.join(nichos_usados)}. As ofertas com preço indicam loja, data da conferência e eventual cupom. A análise é editorial; não são testes físicos dos produtos.", "",
              "Os links de compra são links de afiliado. Preço, estoque e cupom podem mudar; o valor final é sempre o da loja.", "",
              "## Seções", f"- [Todas as ofertas]({SITE}/): {len(produtos)} ofertas ativas, atualizado em {atualizado}"]
    linhas += [f"- [{n}]({SITE}/{slug(n)}/)" for n in nichos_usados]
    linhas += [f"- [Cupom Mercado Livre]({SITE}/cupom/mercado-livre/): ofertas com cupom e como ativar", f"- [Viagens]({SITE}/viagens/): pacotes nacionais e internacionais com voo e hotel, carro, ingressos e passeios", f"- [Como conferimos]({SITE}/sobre/)"]
    if esims():
        linhas += [f"- [eSIM internacional]({SITE}/viagens/esim/): internet para viagem fora do Brasil"]
    linhas += [f"- [Calendário de promoções]({SITE}/datas/)"] + [f"- [{nome} {d.year}]({SITE}/datas/{sl}/): {data_txt(d)}" for sl, nome, d, *_ in datas_ord() if data_indexavel(d)]
    linhas += ["", "## Guias de compra"] + [f"- [{g['h1']}]({SITE}/guia/{g['slug']}/): {g['chamada']}" for g in guias_conta()] + ([f"- [Bicicleta aro 29: qual comprar]({SITE}/guia/{ARO29['slug']}/): {len(aro29())} modelos comparados"] if len(aro29()) >= 4 else []) + [f"- [Ofertas de {lc(g['cat'])}]({SITE}/guia/{g['slug']}/): {len(g['ps'])} ofertas" for g in gs]
    linhas += [f"- [Quanto custa um kit escolar básico?]({SITE}{GUIA_ESCOLAR}): orçamento calculado a partir de ofertas recentes do mesmo marketplace"]
    if AULAS_NO_AR and len(aulas()) >= 4:
        linhas += [f"- [Volta às aulas {AULAS_ANO}]({SITE}/volta-as-aulas/): ofertas escolares"]
    if VERAO_NO_AR and verao():
        linhas += [f"- [Ofertas de verão]({SITE}/verao/)"]
    linhas += ["", "## Ofertas"] + [f"- [{p['titulo']}]({SITE}/oferta/{p['slug']}/): {_rs(p['preco'])}" + (f" (era {_rs(p['antigo'])}, {_pct(p)}% off)" if _pct(p) else "") + (", com cupom" if p.get("cupom") else "") + f", {p['loja']}, {p['nicho']}, conferido em {p.get('data', '')}" for p in produtos]
    linhas += [f"- [{p['titulo']}]({SITE}/oferta/{p['slug']}/): preço na {p['loja']}, {p['nicho']}" for p in sem_preco]
    if sem_preco or cfg.get("amazon"):
        linhas += [f"- [Ofertas Amazon]({SITE}/cupom/amazon/): vitrines de ofertas e produtos escolhidos na Amazon"]
    linhas += ["", "## Outros", f"- [Instalar o app]({SITE}/app/)", f"- [Política de privacidade]({SITE}/privacidade/)"]
    return "\n".join(linhas) + "\n"



def loja_sem_cupom_page(loja, ps):
    """Loja cujas ofertas são conferidas por API e não têm cupom (ex.: Shopee): página de ofertas, sem falar em cupom."""
    sl = slug(loja)
    url = f"/cupom/{sl}/"
    maior = max((_pct(p) for p in ps), default=0)
    Mes = MES[:1].upper() + MES[1:]
    na = ("na " if loja in ("Shopee", "Amazon", "Magalu") else "no ") + loja
    def item(p):
        d = _pct(p)
        selo = f'<span class="cp-val">{d}% OFF</span>' if d else '<span class="cp-val">Oferta</span>'
        de = f"<s>{_rs(p['antigo'])}</s> " if d else ""
        return f"""<li class="cp"><div class="cp-esq">{selo}<span class="cp-tipo">DESCONTO</span></div>
<div class="cp-meio"><h3><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a></h3><p class="g-preco">{de}{_rs(p['preco'])} · {e(p['nicho'])} · conferido {e(dm(p.get('data')))}</p><p class="cp-regra">Desconto direto no anúncio. O preço pode variar por cor ou tamanho.</p></div>
<a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">Ver oferta{I_ARROW}</a></li>"""
    faq = [(f"Como são escolhidas as ofertas {na}?", f"Só entram produtos com desconto, nota alta e muitas vendas {na}. Conferimos todos os dias pelo sistema oficial de afiliados da loja e tiramos do ar a oferta que encerrou, perdeu o desconto ou subiu de preço."),
           ("Com que frequência a página é atualizada?", f"Todo dia. A última conferência foi em {atualizado}."),
           ("Quanto custa comprar pelo link?", f"Nada. Somos afiliados: quando você compra pelo link, a loja pode nos pagar uma comissão, sem custo extra para você.")]
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    corpo = f"""<main><article class="review guia"><div class="meta"><span class="loja">{e(loja)}</span><span class="conf">{I_CHECK}atualizado {e(dm(atualizado))}</span></div>
<h1>{e(f"Ofertas {na} de {Mes}")}</h1><p>{e(f"Ofertas com desconto {na}, conferidas todos os dias. O preço final é sempre o da loja.")}</p>
<div class="cont"><div><b>{len(ps)}</b><span>ofertas ativas</span></div><div><b>{maior}%</b><span>maior desconto</span></div><div><b>{e(dm(atualizado))}</b><span>última conferência</span></div></div>
<h2 class="g-faq">Ofertas com desconto</h2><ul class="cps">{''.join(item(p) for p in ps)}</ul>
<h2 class="g-faq">Perguntas frequentes</h2>{perguntas}
<p class="nota">Preços vistos em {e(atualizado)}. Podem mudar ou esgotar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    ld = jsonld(itemlist(ps), migalhas([("Cupons", "/cupom/"), (loja, url)]),
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in faq]})
    title = f"Ofertas {loja} {Mes.replace(' de ', ' ')}: {len(ps)} ofertas com até {maior}% OFF"
    desc = f"{len(ps)} ofertas {na} com até {maior}% de desconto, conferidas em {atualizado}."
    return pagina(f"{title} | {NOME}", desc[:160], url, corpo, "cupom", busca=False, extra_head=ld)


def shopee_page(ps):
    """Vitrine com foto só das ofertas da Shopee (compra por impulso: foto e preço vendem mais que lista de texto)."""
    return lista(ps, "Ofertas da Shopee", f"{len(ps)} ofertas da Shopee com nota alta e muitas vendas, conferidas em {atualizado}. Beleza, moda, casa e mais.", "/cupom/shopee/", aba="cupom")


def loja_page(loja, ps):
    sl = slug(loja)
    url = f"/cupom/{sl}/"
    cup = [p for p in ps if p.get("cupom")]
    outras = [p for p in ps if not p.get("cupom")]
    maior = max((_pct(p) for p in ps), default=0)
    Mes = MES[:1].upper() + MES[1:]
    if not cup:
        return loja_sem_cupom_page(loja, ps)
    titulo_h1 = f"Cupons {loja} de {Mes}"
    def item(p):
        d = _pct(p)
        selo = f'<span class="cp-val">{d}% OFF</span>' if d else '<span class="cp-val">Oferta</span>'
        regra = ("Preço já com o cupom. Ative o cupom no anúncio antes de pagar." if "à parte" not in (p.get("contras") or "") else "Cupom à parte: ative no anúncio antes de pagar. Pode ter valor mínimo.") if p.get("cupom") else "Desconto direto, sem precisar de cupom."
        de = f"<s>{_rs(p['antigo'])}</s> " if d else ""
        return f"""<li class="cp"><div class="cp-esq">{selo}<span class="cp-tipo">{'CUPOM' if p.get('cupom') else 'DESCONTO'}</span></div>
<div class="cp-meio"><h3><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a></h3><p class="g-preco">{de}{_rs(p['preco'])} · {e(p['nicho'])} · conferido {e(dm(p.get('data')))}</p><p class="cp-regra">{e(regra)}</p></div>
<a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">{'Pegar cupom' if p.get('cupom') else 'Ver oferta'}{I_ARROW}</a></li>"""
    faq = [(f"Como usar cupom no {loja}?", f"Clique em Pegar cupom, entre na sua conta do {loja} e toque em ativar cupom na página do produto. O desconto aparece no resumo da compra, antes de pagar."),
           (f"Por que o cupom do {loja} não funcionou?", "Os motivos mais comuns são: o cupom esgotou, a compra não atingiu o valor mínimo, o produto é de outro vendedor ou o cupom é só para a primeira compra. Confira as regras no anúncio."),
           ("Posso usar mais de um cupom na mesma compra?", f"Em geral o {loja} aceita um cupom por compra. Escolha o que dá mais desconto no total."),
           (f"Os cupons do {loja} são de verdade?", f"Sim. Todos os cupons desta página aparecem no próprio anúncio do {loja}. Conferimos cada oferta logados na loja todos os dias e tiramos do ar a que perdeu o cupom ou o desconto."),
           ("Com que frequência a página é atualizada?", f"Todo dia. A última conferência foi em {atualizado}."),
           ("Quanto custa usar os cupons?", f"Nada. Somos afiliados: quando você compra pelo link, o {loja} pode nos pagar uma comissão, sem custo extra para você.")]
    fretes = [p for p in cup if p.get("frete")]
    faq[1:1] = [(f"Existe cupom do {loja} para qualquer produto?", f"Os desta página não: cada um vale para o anúncio indicado. O {loja} às vezes libera cupons gerais, com valor mínimo e prazo curto; eles aparecem na área de cupons da sua conta.")]
    if fretes:
        barato = min(fretes, key=lambda p: p["preco"])
        faq[2:2] = [("Quais ofertas com cupom têm frete grátis hoje?", f"{len(fretes)} das {len(cup)} ofertas com cupom mostram frete grátis. A mais barata é {barato['titulo']}, por {_rs(barato['preco'])}. O frete pode mudar conforme o CEP.")]
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    passos = f"<ol class='passos'><li>Escolha a oferta e toque em <b>Pegar cupom</b></li><li>Entre na sua conta do {e(loja)}</li><li>Na página do produto, toque em <b>ativar cupom</b></li><li>Confira o desconto no resumo antes de pagar</li></ol>"
    gs = montar_guias()
    rel = "".join(f'<a href="/guia/{g["slug"]}/">{'Cupom' if any(p.get('cupom') for p in g['ps']) else 'Ofertas'} de {e(lc(g["cat"]))}</a>' for g in gs) + "".join(f'<a href="/{slug(n)}/">Ofertas de {e(lc(n))}</a>' for n in nichos_usados)
    corpo = f"""<main><article class="review guia"><div class="meta"><span class="loja">{e(loja)}</span><span class="conf">{I_CHECK}atualizado {e(dm(atualizado))}</span></div>
<h1>{e(titulo_h1)}</h1><p>{e(f"Ofertas do {loja} com cupom ou desconto, conferidas logados na loja em {atualizado}. O preço mostrado já considera o cupom quando ele vem aplicado.")}</p>
<div class="cont"><div><b>{len(cup)}</b><span>com cupom</span></div><div><b>{len(ps)}</b><span>ofertas ativas</span></div><div><b>{maior}%</b><span>maior desconto</span></div><div><b>{e(dm(atualizado))}</b><span>última conferência</span></div></div>
<h2 class="g-faq">Cupons ativos</h2><ul class="cps">{''.join(item(p) for p in cup)}</ul>
{f'<h2 class="g-faq">Ofertas com desconto direto</h2><ul class="cps">{"".join(item(p) for p in outras)}</ul>' if outras else ''}
<h2 class="g-faq">Como usar o cupom do {e(loja)}</h2>{passos}
<h2 class="g-faq">Como conferimos</h2><p>Cada oferta é aberta todos os dias numa conta logada do {e(loja)}, porque o cupom só aparece para quem está logado. Se o cupom some, o preço sobe demais ou o anúncio sai do ar, a oferta é retirada do site. <a href="/sobre/">Saiba mais</a></p>
<h2 class="g-faq">Perguntas frequentes</h2>{perguntas}
<h2 class="g-faq">Veja também</h2><p class="rel">{rel}</p>
<p class="nota">Preços e cupons vistos em {e(atualizado)}. Podem mudar ou esgotar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    ld = jsonld(itemlist(cup + outras), migalhas([("Cupons", "/cupom/"), (loja, url)]),
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in faq]})
    title = f"Cupom {loja} hoje: {len(cup)} ofertas com cupom ({MES})"
    desc = f"{len(cup)} ofertas do {loja} com cupom e até {maior}% de desconto, conferidas em {atualizado}. Veja como ativar o cupom e as regras."
    return pagina(f"{title} | {NOME}", desc[:160], url, corpo, "cupom", busca=False, extra_head=ld)


def cupom_index(lojas):
    itens = "".join(f'<li><h2><a href="/cupom/{slug(l)}/">{"Cupom" if any(p.get("cupom") for p in ps) else "Ofertas"} {e(l)}</a></h2><p class="g-preco">{sum(1 for p in ps if p.get("cupom"))} com cupom · {len(ps)} ofertas</p></li>' for l, ps in lojas.items())
    if sem_preco or cfg.get("amazon"):
        itens += f'<li><h2><a href="/cupom/amazon/">Ofertas Amazon</a></h2><p class="g-preco">Ofertas do Dia, mais vendidos e {sum(1 for p in sem_preco if p["loja"] == "Amazon")} escolhidos</p></li>'
    corpo = f'<main><article class="review guia"><h1>Cupons por loja</h1><p>Cupons e ofertas conferidos todos os dias, separados por loja.</p><ol class="g-lista">{itens}</ol></article>{lateral()}</main>'
    return pagina(f"Cupons por loja | {NOME}", f"Cupons de desconto por loja, conferidos em {atualizado}.", "/cupom/", corpo, "cupom", busca=False, extra_head=jsonld(migalhas([("Cupons", "/cupom/")])))


SOBRE = """<main><article class="review"><h1>Como conferimos as ofertas</h1>
<p>O Vale o Cupom reúne ofertas com cupom, desconto de verdade ou bom preço. Não inventamos código e não publicamos oferta que não abrimos.</p>
<h2 class="h3">Antes de publicar</h2><p>Abrimos cada anúncio numa conta logada da loja, porque o cupom e o preço com cupom só aparecem para quem está logado. Entra oferta com cupom ativo ou preço anterior riscado pela própria loja, e sem anúncio patrocinado. Quando escolhemos um produto só pelo bom preço, sem desconto, a página avisa. Na Shopee, conferimos preço, desconto e validade da oferta todos os dias pelo sistema oficial de afiliados da loja, e só entram produtos com nota alta e muitas vendas.</p>
<h2 class="h3">Todo dia</h2><p>Uma conferência automática checa se o anúncio continua no ar. Depois, uma revisão logada confere preço e cupom de cada oferta. Sai do site a oferta que perdeu o cupom, o desconto ou o estoque. A data de conferência aparece em cada oferta.</p>
<h2 class="h3">Prós e contras</h2><p>Cada oferta tem uma análise editorial do anúncio, com pontos fortes e pontos de atenção, como cupom à parte, valor mínimo ou frete. Não afirmamos ter usado ou testado fisicamente os produtos. As notas e quantidades vendidas que mostramos pertencem à loja, não são avaliações próprias.</p>
<h2 class="h3">O que significam os preços</h2><p>Quando exibimos um desconto, a comparação é com o preço anterior informado no anúncio, e não um histórico próprio de todo o mercado. Mostramos a data da conferência; preço, frete, disponibilidade e elegibilidade de cupom podem mudar por conta, região e horário. Na Amazon, ofertas sem dados de preço disponibilizados pela API remetem à página da loja.</p>
<h2 class="h3">Como ganhamos dinheiro</h2><p>Somos afiliados. Quando você compra por um link daqui, a loja pode nos pagar uma comissão, sem custo extra para você. A seleção e a ordem podem considerar desconto, cupom, variedade, marcas, datas sazonais e campanhas de comissão adicional. Nos guias que calculam um orçamento, usamos os critérios de seleção e as fontes indicados na própria página.</p>
<h2 class="h3">Onde nos seguir</h2><p>{redes}</p></article>{lat}</main>"""





def _nth_weekday(ano, mes, wd, n):
    d = date(ano, mes, 1)
    d += timedelta(days=(wd - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


DATAS = [  # slug, nome, função(ano)->data, é presente?, para quem
    ("natal", "Natal", lambda a: date(a, 12, 25), True, "a família e os amigos"),
    ("dia-do-consumidor", "Dia do Consumidor", lambda a: date(a, 3, 15), False, ""),
    ("dia-das-maes", "Dia das Mães", lambda a: _nth_weekday(a, 5, 6, 2), True, "a mãe"),
    ("dia-dos-namorados", "Dia dos Namorados", lambda a: date(a, 6, 12), True, "o namorado ou a namorada"),
    ("dia-dos-pais", "Dia dos Pais", lambda a: _nth_weekday(a, 8, 6, 2), True, "o pai"),
    ("dia-das-criancas", "Dia das Crianças", lambda a: date(a, 10, 12), True, "as crianças"),
    ("11-11", "11.11", lambda a: date(a, 11, 11), False, ""),
    ("black-friday", "Black Friday", lambda a: _nth_weekday(a, 11, 3, 4) + timedelta(days=1), False, ""),
    ("12-12", "12.12", lambda a: date(a, 12, 12), False, ""),
]
SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def proxima(fn):
    h = HOJE_BR
    d = fn(h.year)
    return d if d >= h else fn(h.year + 1)


def data_txt(d):
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


# Todas as páginas de data mostram a mesma lista de ofertas (93% a 97% de texto igual entre elas). Longe da data,
# são cópias umas das outras: ficam no ar para quem navega, mas só pedem lugar no Google a 90 dias da data.
DATA_INDEXA_DIAS = 90


def data_indexavel(d):
    return (d - HOJE_BR).days <= DATA_INDEXA_DIAS


def datas_ord():
    return sorted(((sl, nome, proxima(fn), pres, quem) for sl, nome, fn, pres, quem in DATAS), key=lambda x: x[2])


def data_page(sl, nome, d, pres, quem):
    url = f"/datas/{sl}/"
    faltam = (d - HOJE_BR).days
    ps = sorted(produtos, key=lambda p: (not p.get("cupom"), -_pct(p)))
    ncup = sum(1 for p in ps if p.get("cupom"))
    if pres:
        h1 = f"Presentes de {nome} {d.year} com cupom"
        intro = f"{nome} é {'hoje' if faltam == 0 else f'em {data_txt(d)}, daqui a {faltam} dias'}. Separamos presentes para {quem} com cupom ou desconto, conferidos em {atualizado}, por faixa de preço."
        title = f"Presentes de {nome} {d.year} com cupom: até {max(_pct(p) for p in ps)}% OFF"
    else:
        h1 = f"{nome} {d.year}: ofertas e cupons"
        intro = f"{nome} {d.year} é {'hoje' if faltam == 0 else f'em {data_txt(d)}, daqui a {faltam} dias'}. Enquanto a data não chega, veja as ofertas com cupom já conferidas em {atualizado}. Esta página é atualizada todos os dias."
        title = f"{nome} {d.year}: cupons e ofertas com até {max(_pct(p) for p in ps)}% OFF"
    blocos = ""
    for k, rotulo, lo, hi in FAIXAS:
        grupo = [p for p in ps if lo <= p["preco"] < hi]
        if not grupo:
            continue
        itens = "".join(f"""<li><h3><a href="/oferta/{e(p['slug'])}/">{e(p['titulo'])}</a></h3><p class="g-preco">{f"<s>{_rs(p['antigo'])}</s> " if _pct(p) else ""}{_rs(p['preco'])}{f" · {_pct(p)}% OFF" if _pct(p) else ""}{" · com cupom" if p.get("cupom") else ""}{" · frete grátis" if p.get("frete") else ""} · conferido {e(dm(p.get('data')))}</p>
<p><a class="btn" href="{e(p['link'])}" target="_blank" rel="sponsored noopener">{"Pegar cupom" if p.get("cupom") else "Ver oferta"}{I_ARROW}</a> <a class="g-rev" href="/oferta/{e(p['slug'])}/">Prós e contras</a></p></li>""" for p in grupo)
        blocos += f'<h2 class="g-faq">{"Presentes" if pres else "Ofertas"} {lc(rotulo)}</h2><ol class="g-lista">{itens}</ol>'
    faq = [(f"Quando é {nome} {d.year}?", f"{nome} {d.year} é {SEMANA[d.weekday()]}, {data_txt(d)}."),
           ("Quando devo comprar para chegar a tempo?", "Quanto antes, melhor. O prazo de entrega muda por produto, vendedor e CEP: confira a data prevista no anúncio antes de pagar."),
           ("Como uso o cupom?", "Abra a oferta pelo botão, entre na sua conta da loja e ative o cupom na página do produto. O desconto aparece no resumo antes de pagar. Alguns cupons têm valor mínimo."),
           ("Os preços da página são garantidos?", f"Não. Conferimos todos os dias, a última vez em {atualizado}, mas preço, estoque e cupom mudam a qualquer hora. O valor final é o da loja.")]
    if not pres:
        faq.insert(1, (f"Vale esperar o {nome} para comprar?", "Depende. Nas datas de promoção as lojas costumam liberar cupons extras, mas também há produtos que sobem de preço antes. Compare com o preço anterior mostrado aqui e com o histórico do anúncio."))
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    outras = "".join(f'<a href="/datas/{s2}/">{e(n2)}</a>' for s2, n2, *_ in datas_ord() if s2 != sl)
    corpo = f"""<main><article class="review guia"><div class="meta"><span>{e(data_txt(d))}</span><span class="conf">{I_CHECK}atualizado {e(dm(atualizado))}</span></div>
<h1>{e(h1)}</h1><p>{e(intro)}</p>
<div class="cont"><div><b>{faltam}</b><span>{'dia' if faltam == 1 else 'dias'} para a data</span></div><div><b>{ncup}</b><span>com cupom</span></div><div><b>{max(_pct(p) for p in ps)}%</b><span>maior desconto</span></div><div><b>{e(dm(atualizado))}</b><span>última conferência</span></div></div>
{blocos}<h2 class="g-faq">Perguntas frequentes</h2>{perguntas}
<h2 class="g-faq">Outras datas</h2><p class="rel">{outras}<a href="/cupom/mercado-livre/">Cupom Mercado Livre</a></p>
<p class="nota">Preços e cupons vistos em {e(atualizado)}. Podem mudar ou esgotar a qualquer momento, o valor final é o da loja</p></article>{lateral()}</main>"""
    ld = jsonld(itemlist(ps), migalhas([("Datas", "/datas/"), (nome, url)]),
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": a, "acceptedAnswer": {"@type": "Answer", "text": b}} for a, b in faq]})
    if not data_indexavel(d):
        ld += '<meta name="robots" content="noindex,follow">'
    desc = f"{h1}: {ncup} ofertas com cupom conferidas em {atualizado}, até {max(_pct(p) for p in ps)}% OFF. {nome} é em {data_txt(d)}."
    return pagina(f"{title} | {NOME}", desc[:160], url, corpo, "data-" + sl, busca=False, extra_head=ld)


def datas_index():
    ds = datas_ord()
    _, prox, dp, *_ = ds[0]
    ano = dp.year
    itens = "".join(f'<li><h2><a href="/datas/{sl}/">{e(nome)} {d.year}</a></h2><p class="g-preco">{SEMANA[d.weekday()]}, {data_txt(d)} · faltam {(d - HOJE_BR).days} dias</p></li>' for sl, nome, d, *_ in ds)
    faq = [("Qual é o próximo dia de promoção?", f"{prox}, {SEMANA[dp.weekday()]}, {data_txt(dp)}."),
           ("O que são 11.11 e 12.12?", "São as datas duplas: dias em que o número do mês se repete (11 de novembro, 12 de dezembro) e as lojas online fazem campanha de um dia. Muitas repetem a ideia nos outros meses, como 2.2 e 3.3."),
           ("Preciso esperar uma dessas datas para pagar menos?", f"Não. Hoje há {sum(1 for p in produtos if _pct(p) >= 30)} ofertas no site com 30% ou mais de desconto sobre o preço anterior mostrado pela loja.")]
    perguntas = "".join(f"<h3>{e(a)}</h3><p>{e(b)}</p>" for a, b in faq)
    corpo = f"""<main><article class="review guia"><h1>Dias de promoção em {ano}: calendário das datas</h1><p>A próxima data é {e(prox)}, em {data_txt(dp)}. Abaixo estão as principais datas de compras, na ordem em que chegam.</p>
<p><a class="btn" href="/">Ver ofertas de hoje{I_ARROW}</a></p><ol class="g-lista">{itens}</ol><h2 class="g-faq">Perguntas frequentes</h2>{perguntas}</article>{lateral()}</main>"""
    return pagina(f"Dias de promoção {ano}: calendário das datas | {NOME}", f"Quando é cada dia de promoção em {ano}: {prox}, Dia das Mães, Black Friday, Natal e mais, com o dia da semana e quantos dias faltam."[:160], "/datas/", corpo, busca=False, extra_head=jsonld(migalhas([("Datas", "/datas/")])))


def encerrada_page(p):
    parecidas = [q for q in produtos if (q.get("cat") or q["nicho"]) == (p.get("cat") or p["nicho"])]
    parecidas += [q for q in produtos if q["nicho"] == p["nicho"] and q not in parecidas]
    parecidas = sorted(parecidas[:12], key=lambda q: (not q.get("cupom"), -_pct(q)))[:4]
    itens = "".join(f"""<li><h3><a href="/oferta/{e(q['slug'])}/">{e(q['titulo'])}</a></h3><p class="g-preco">{_rs(q['preco'])}{f" · {_pct(q)}% OFF" if _pct(q) else ""}{" · com cupom" if q.get("cupom") else ""}</p>
<p><a class="btn" href="{e(q['link'])}" target="_blank" rel="sponsored noopener">{"Pegar cupom" if q.get("cupom") else "Ver oferta"}{I_ARROW}</a></p></li>""" for q in parecidas)
    corpo = f"""<main><article class="review guia"><div class="meta"><span class="loja">{e(p['loja'])}</span><span>{e(p.get('cat') or p['nicho'])}</span></div>
<h1>Oferta encerrada: {e(p['titulo'])}</h1><p>Esta oferta acabou: o cupom ou o desconto saiu, ou o anúncio foi encerrado. Veja ofertas parecidas, conferidas em {e(atualizado)}.</p>
<div class="vitrine"><div class="img"><img src="{e(p.get('img'))}" alt="{e(p['titulo'])}" style="opacity:.55"></div><div class="canhoto"><div class="por" style="color:var(--t3)">Encerrada</div><a class="btn" href="/{slug(p['nicho'])}/">Ver ofertas atuais{I_ARROW}</a></div></div>
<h2 class="g-faq">Ofertas parecidas</h2><ol class="g-lista">{itens}</ol></article>{lateral()}</main>"""
    return pagina(f"Oferta encerrada: {p['titulo']} | {NOME}", f"A oferta de {p['titulo']} acabou. Veja ofertas parecidas com cupom, conferidas em {atualizado}."[:160],
                  f"/oferta/{p['slug']}/", corpo, p["nicho"], busca=False, extra_head='<meta name="robots" content="noindex,follow">')


ROBOS_IA = ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "Perplexity-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "Google-Extended", "Applebot-Extended", "Bingbot", "Googlebot"]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    urls = ["/", "/privacidade/"]
    (OUT / "index.html").write_text(lista(produtos, "Ofertas com cupom de hoje", f"Cupons e ofertas conferidos hoje ({MES}): {sum(1 for p in produtos if p.get('cupom'))} com cupom, até {max(_pct(p) for p in produtos)}% OFF. Ciclismo, esporte, calçados e roupas.", "/"), encoding="utf-8")
    for n in nichos_usados:
        ps = [p for p in produtos if p["nicho"] == n]
        nsp = sum(1 for p in sem_preco if p["nicho"] == n)
        (OUT / slug(n)).mkdir()
        (OUT / slug(n) / "index.html").write_text(lista(ps, f"Ofertas de {n}", f"{'Cupom de desconto' if any(p.get('cupom') for p in ps) else 'Desconto'} em {lc(n)}: {len(ps) + nsp} ofertas conferidas em {atualizado}, até {max((_pct(p) for p in ps), default=0)}% OFF.", f"/{slug(n)}/", n), encoding="utf-8")
        urls.append(f"/{slug(n)}/")
    for n, s, cats in SUBSECOES:
        ps = subsecao(cats)
        if ps:
            d = OUT / slug(BIKE) / s
            d.mkdir()
            oque = "Bomba elétrica, farol, luz traseira, capacete e peças" if s == "acessorios" else "Bicicletas aro 29, infantis, BMX e elétricas"
            (d / "index.html").write_text(lista(ps, f"Ofertas de {lc(n)}", f"{oque}: {len(ps)} ofertas conferidas em {atualizado}, até {max(_pct(p) for p in ps)}% OFF.", f"/{slug(BIKE)}/{s}/", BIKE, aba="sub"), encoding="utf-8")
            urls.append(f"/{slug(BIKE)}/{s}/")
    vs = verao()
    if VERAO_NO_AR and vs:
        (OUT / "verao").mkdir()
        (OUT / "verao" / "index.html").write_text(lista(vs, "Ofertas de verão", f"Ar-condicionado, ventilador, climatizador, piscina e itens de praia: {len(vs)} ofertas conferidas em {atualizado}, até {max(_pct(p) for p in vs)}% OFF.", "/verao/", aba="verao"), encoding="utf-8")
        urls.append("/verao/")
    vs = aulas()
    if AULAS_NO_AR and len(vs) >= 4:
        (OUT / "volta-as-aulas").mkdir()
        (OUT / "volta-as-aulas" / "index.html").write_text(lista(vs, f"Volta às aulas {AULAS_ANO}", f"Mochila, tênis escolar, lancheira e material para a volta às aulas {AULAS_ANO}: {len(vs)} ofertas a partir de {_rs(min(p['preco'] for p in vs))}, conferidas em {atualizado}.", "/volta-as-aulas/", aba="aulas"), encoding="utf-8")
        urls.append("/volta-as-aulas/")
    (OUT / "viagens").mkdir()
    (OUT / "viagens" / "index.html").write_text(viagens_page(), encoding="utf-8")
    urls.append("/viagens/")
    if esims():
        (OUT / "viagens" / "esim").mkdir()
        (OUT / "viagens" / "esim" / "index.html").write_text(esim_page(), encoding="utf-8")
        urls.append("/viagens/esim/")
    for p in produtos:
        d = OUT / "oferta" / p["slug"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(review(p), encoding="utf-8")
        urls.append(f"/oferta/{p['slug']}/")
    for p in sem_preco:
        d = OUT / "oferta" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(review_sp(p), encoding="utf-8")
        urls.append(f"/oferta/{p['slug']}/")
    ativos = {p["slug"] for p in produtos + sem_preco}
    for p in encerrados:
        if p["slug"] in ativos:
            continue
        d = OUT / "oferta" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(encerrada_page(p), encoding="utf-8")
    (OUT / "app").mkdir()
    (OUT / "app" / "index.html").write_text(app_page(), encoding="utf-8")
    urls.append("/app/")
    gs = montar_guias()
    (OUT / "guia").mkdir()
    (OUT / "guia" / "index.html").write_text(guias_index(gs), encoding="utf-8")
    urls.append("/guia/")
    (OUT / GUIA_ESCOLAR.strip("/")).mkdir()
    (OUT / GUIA_ESCOLAR.strip("/") / "index.html").write_text(guia_escolar_page(), encoding="utf-8")
    urls.append(GUIA_ESCOLAR)
    for g in gs:
        (OUT / "guia" / g["slug"]).mkdir()
        (OUT / "guia" / g["slug"] / "index.html").write_text(guia_page(g), encoding="utf-8")
        urls.append(f"/guia/{g['slug']}/")
    for g in guias_conta():
        (OUT / "guia" / g["slug"]).mkdir()
        (OUT / "guia" / g["slug"] / "index.html").write_text(guia_conta_page(g), encoding="utf-8")
        urls.append(f"/guia/{g['slug']}/")
    if len(aro29()) >= 4:
        (OUT / "guia" / ARO29["slug"]).mkdir()
        (OUT / "guia" / ARO29["slug"] / "index.html").write_text(aro29_page(), encoding="utf-8")
        urls.append(f"/guia/{ARO29['slug']}/")
    lojas = {}
    for p in produtos:
        lojas.setdefault(p["loja"], []).append(p)
    (OUT / "cupom").mkdir()
    (OUT / "cupom" / "index.html").write_text(cupom_index(lojas), encoding="utf-8")
    if temas_video():
        (OUT / "em-video").mkdir()
        (OUT / "em-video" / "index.html").write_text(video_page(), encoding="utf-8")
        urls.append("/em-video/")
    if sem_preco or cfg.get("amazon"):
        (OUT / "cupom" / "amazon").mkdir()
        (OUT / "cupom" / "amazon" / "index.html").write_text(amazon_page(), encoding="utf-8")
        urls.append("/cupom/amazon/")
    urls.append("/cupom/")
    for l, ps in lojas.items():
        (OUT / "cupom" / slug(l)).mkdir()
        (OUT / "cupom" / slug(l) / "index.html").write_text(shopee_page(ps) if l == "Shopee" else loja_page(l, ps), encoding="utf-8")
        urls.append(f"/cupom/{slug(l)}/")
    redes = " · ".join(x for x in [f'<a href="{e(cfg["tele"])}">Telegram</a>' if cfg.get("tele") else "", '<a href="https://www.instagram.com/valeocupom/">Instagram @valeocupom</a>', f'<a href="{e(TIKTOK)}">TikTok @valeocupom</a>'] if x)
    (OUT / "sobre").mkdir()
    (OUT / "sobre" / "index.html").write_text(pagina(f"Como conferimos as ofertas | {NOME}", "Como o Vale o Cupom escolhe e confere cada oferta e cupom, todos os dias.", "/sobre/", SOBRE.format(redes=redes, lat=lateral()), busca=False), encoding="utf-8")
    urls.append("/sobre/")
    (OUT / "datas").mkdir()
    (OUT / "datas" / "index.html").write_text(datas_index(), encoding="utf-8")
    urls.append("/datas/")
    for sl, nome, d, pres, quem in datas_ord():
        (OUT / "datas" / sl).mkdir()
        (OUT / "datas" / sl / "index.html").write_text(data_page(sl, nome, d, pres, quem), encoding="utf-8")
        if data_indexavel(d):
            urls.append(f"/datas/{sl}/")
    (OUT / "llms.txt").write_text(llms_txt(gs), encoding="utf-8")
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    (OUT / "links").mkdir()
    (OUT / "links" / "index.html").write_text(links_page(), encoding="utf-8")
    (OUT / "cookies").mkdir()
    (OUT / "cookies" / "index.html").write_text(pagina(f"Como usamos cookies | {NOME}", "O que os cookies do Vale o Cupom registram e como desligar.", "/cookies/", COOKIES.format(lat=lateral()), busca=False, extra_head='<meta name="robots" content="noindex">'), encoding="utf-8")
    (OUT / "privacidade").mkdir()
    (OUT / "privacidade" / "index.html").write_text(pagina(f"Política de privacidade | {NOME}", "Como o Vale o Cupom trata seus dados.", "/privacidade/", PRIV.format(lat=lateral()), busca=False), encoding="utf-8")
    # lastmod só onde a data é verdadeira: ofertas (dia da conferência) e listas que mudam com elas. Páginas fixas ficam sem.
    mods = {f"/oferta/{p['slug']}/": iso_data(p) for p in produtos + sem_preco}
    ultima = max((d for d in mods.values() if d), default=None)
    for g in gs:
        mods[f"/guia/{g['slug']}/"] = max((d for p in g["ps"] if (d := iso_data(p))), default=None)
    for g in guias_conta():
        usadas = [p for gr in g["ofertas"]["grupos"] for p in sorted(
            (p for p in produtos if p.get("cat") in g["cats"] and re.search(gr["inclui"], p["titulo"], re.I)),
            key=lambda p: p["preco"])[:gr["max"]]]
        mods[f"/guia/{g['slug']}/"] = max([g.get("revisado", g["data"])] + [d for p in usadas if (d := iso_data(p))])
    if len(aro29()) >= 4:
        mods[f"/guia/{ARO29['slug']}/"] = max((d for p in aro29() if (d := iso_data(p))), default=None)
    mods[GUIA_ESCOLAR] = max([GUIA_ESCOLAR_PUBLICADO] + [iso_data(p) for _, p in itens_kit_escolar() if p])
    fixas = ("/privacidade/", "/app/")
    mods["/sobre/"] = GUIA_ESCOLAR_PUBLICADO
    def mod(u):
        d = mods.get(u, ultima)
        return f"<lastmod>{d}</lastmod>" if d and u not in fixas else ""
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{SITE}{u}</loc>{mod(u)}</url>" for u in urls) + "</urlset>\n", encoding="utf-8")
    (OUT / "favicon-v2.svg").write_text(TICKET.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" '), encoding="utf-8")
    if (BASE / "ig" / "thumb").exists():
        (OUT / "ig").mkdir(exist_ok=True)
        for f in feed_ig(12):
            shutil.copy(BASE / "ig" / "thumb" / f, OUT / "ig" / f)
    for f in (BASE / "vale_static").iterdir():
        shutil.copy(f, OUT / f.name)
    # Cache longo para arquivos que quase não mudam (o Cloudflare Pages lê o _headers). HTML segue sem cache.
    # Categoria dividida em 24/12 (faróis e lanternas): o endereço antigo do guia continua valendo.
    redir = "" if (OUT / "guia" / "ciclocomputador-gps-e-luzes").exists() else "/guia/ciclocomputador-gps-e-luzes/ /guia/farois-de-bike/ 301\n"
    # Links para a bio de cada rede: o app do TikTok e o do Instagram costumam esconder de onde veio a visita.
    for rede in ("tiktok", "instagram", "facebook", "telegram"):
        redir += "".join(f"/{rede}{b} /?utm_source={rede}&utm_medium=social&utm_campaign=bio 302\n" for b in ("", "/"))
    (OUT / "_redirects").write_text(redir, encoding="utf-8")
    (OUT / CSS_ARQUIVO).write_text(CSS_COMPLETO, encoding="utf-8")
    (OUT / "_headers").write_text(f"/{CSS_ARQUIVO}\n  Cache-Control: public, max-age=31536000, immutable\n"
                                  "/font-*\n  Cache-Control: public, max-age=31536000, immutable\n"
                                  "/icon-*\n  Cache-Control: public, max-age=604800\n"
                                  "/apple-touch-icon-v2.png\n  Cache-Control: public, max-age=604800\n"
                                  "/favicon-v2.svg\n  Cache-Control: public, max-age=604800\n"
                                  "/ig/*\n  Cache-Control: public, max-age=604800\n", encoding="utf-8")
    (OUT / "manifest.webmanifest").write_text(json.dumps(MANIFEST, ensure_ascii=False), encoding="utf-8")
    (OUT / "sw.js").write_text(SW, encoding="utf-8")
    (OUT / "robots.txt").write_text("".join(f"User-agent: {r}\nAllow: /\n\n" for r in ROBOS_IA) + f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (OUT / "404.html").write_text(pagina(f"Página não encontrada | {NOME}", "", "/404", '<main><section class="vazio"><h1 style="font-weight:500">Essa oferta saiu do ar</h1><p><a class="btn" href="/">Ver ofertas de hoje</a></p></section></main>', busca=False, extra_head='<meta name="robots" content="noindex">', canonico=False), encoding="utf-8")
    print(f"vale/: {len(produtos)} ofertas, {len(urls)} páginas")


if __name__ == "__main__":
    main()
