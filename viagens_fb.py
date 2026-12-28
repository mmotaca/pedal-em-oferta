"""Ofertas da página de viagem do Facebook (facebook.json, "fonte": "viagens"): pacotes da Decolar e eSIM da Simbye.

O preço não dá para conferir daqui (a Decolar pede navegador), então só sai o que a revisão logada das 19h abriu há pouco:
pacote conferido até ontem e eSIM conferido nos últimos 7 dias. O resto espera a próxima conferência.
O link vai para o card do destino no nosso site, que mostra o preço do dia e leva à Decolar ou à Simbye pelo link da Awin.
"""
import json
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = "https://valeocupom.com.br"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
PACOTE_DIAS, ESIM_DIAS, ANTECEDENCIA = 1, 7, 7
REPETIR_DIAS = 7  # mesmo destino só volta depois disso
A_CADA_ESIM = 4  # 1 eSIM a cada 4 ofertas; o resto é pacote


def slug(t):
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def reais(v):
    return f"R$ {v:,.0f}".replace(",", ".")


def usd(v):
    return f"US$ {v:.2f}".replace(".", ",")


def periodo(p):
    i, v = date.fromisoformat(p["ida"]), date.fromisoformat(p["volta"])
    m = lambda d: MESES[d.month - 1]
    return f"{i.day} a {v.day} de {m(v)}" if i.month == v.month else f"{i.day} de {m(i)} a {v.day} de {m(v)}"


def _ler(arq, chave):
    f = BASE / arq
    return json.loads(f.read_text(encoding="utf-8"))[chave] if f.exists() else []


def _idade(x, dia):
    return (dia - date.fromisoformat(x["conferido"])).days


def fila(estado, dia):
    """Ofertas que podem sair hoje, na ordem: inéditas do menor preço para o maior, depois as postadas há mais tempo."""
    feitos = estado.get("postados", {})
    livre = lambda i: i not in feitos or (dia - date.fromisoformat(feitos[i])).days >= REPETIR_DIAS
    pacotes = [dict(p, id="pacote-" + slug(p["destino"]), tipo="pacote") for p in _ler("viagens.json", "pacotes")
               if p.get("ativo") and _idade(p, dia) <= PACOTE_DIAS and (date.fromisoformat(p["ida"]) - dia).days >= ANTECEDENCIA]
    esims = [dict(d, id="esim-" + slug(d["nome"]), tipo="esim") for d in _ler("esim.json", "destinos")
             if d.get("ativo") and _idade(d, dia) <= ESIM_DIAS]
    ordem = lambda x: (x["id"] in feitos, feitos.get(x["id"], ""), x.get("preco") or x["gb1"])
    pacotes = sorted((p for p in pacotes if livre(p["id"])), key=ordem)
    esims = sorted((d for d in esims if livre(d["id"])), key=lambda x: (x["id"] in feitos, feitos.get(x["id"], "")))
    vez_do_esim = estado.get("ofertas", 0) % A_CADA_ESIM == A_CADA_ESIM - 1
    return esims + pacotes if vez_do_esim else pacotes + esims


def link(x):
    return f"{SITE}/viagens/#{slug(x['destino'])}" if x["tipo"] == "pacote" else f"{SITE}/viagens/esim/#{slug(x['nome'])}"


def legenda(x):
    f, dia = x["foto"], date.fromisoformat(x["conferido"]).strftime("%d/%m")
    if x["tipo"] == "pacote":
        de = f"de {reais(x['antigo'])} " if x.get("antigo") and x["antigo"] > x["preco"] else ""
        por = f"{de}por {reais(x['preco'])}"
        linhas = [f"{x['destino']}: {x['noites']} noites com voo e hotel, {por} por pessoa, mais taxas", f"👉 {link(x)}", "",
                  f"📅 {periodo(x)}, saindo de São Paulo",
                  f"🏨 {x['hotel']}, nota {str(x['nota']).replace('.', ',')}, {x['onde']}{'. Café da manhã incluído' if x.get('cafe') else ''}",
                  f"✈️ {x['voo']}"]
        if x.get("parcelas"):
            linhas.append(f"💳 Em até {x['parcelas']}x sem juros")
        linhas += ["", "Com quem você iria?", "",
                   f"Preço por pessoa em viagem para 2, conferido na Decolar em {dia}. Muda conforme a procura."]
    else:
        linhas = [f"Internet {x['de'].replace('da ', 'na ', 1).replace('dos ', 'nos ', 1).replace('do ', 'no ', 1).replace('de ', 'em ', 1)} a partir de {usd(x['gb1'])}, sem trocar de chip",
                  f"👉 {link(x)}", "", "O eSIM é um chip digital: você compra antes, instala no Wi-Fi de casa e liga quando pousar.", "",
                  f"📶 1 GB por 7 dias: {usd(x['gb1'])}", f"📶 5 GB por 30 dias: {usd(x['gb5'])}"]
        if x.get("redes"):
            linhas.append(f"📡 Redes {x['redes']}")
        linhas += ["", "Antes de comprar, digite *#06# no celular: se aparecer um número EID, ele aceita eSIM.", "",
                   f"Preço em dólar, conferido na Simbye em {dia}. Pode mudar."]
    linhas += ["Somos afiliados: podemos receber comissão, sem custo extra para você.", f"Foto: {f['autor']}, {f['licenca']}, via Wikimedia Commons"]
    return "\n".join(linhas)
