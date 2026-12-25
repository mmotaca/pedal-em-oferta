"""Ofertas da Shopee com comissão extra (API oficial de afiliados da Shopee).

Roda 1x por dia no GitHub Actions (shopee.yml) e também antes de cada postagem (postar.py).
1. Confere cada oferta da Shopee já cadastrada em ofertas.json:
   - sumiu da API, acabou o período da comissão extra, a comissão extra zerou,
     o preço subiu demais ou o desconto caiu abaixo do mínimo -> ativo = False
   - senão atualiza preço, preço anterior, comissão e fim do período.
2. Completa até cfg.shopee.meta ofertas ativas da Shopee com itens novos que tenham
   comissão extra (sellerCommissionRate > 0), boa nota, desconto e vendas,
   alternando os nichos. Assim, as expiradas são trocadas por novas sozinhas.

Segredos (GitHub > Settings > Secrets > Actions): SHOPEE_APP_ID e SHOPEE_SECRET,
gerados em https://affiliate.shopee.com.br/open_api (portal de afiliados > Open API).

Uso local:
  python3 shopee.py            confere e completa
  python3 shopee.py --so-conferir
  python3 shopee.py --teste "tenis"   só mostra o que a API devolve para um termo (não grava)
"""
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
API = os.environ.get("SHOPEE_API", "https://open-api.affiliate.shopee.com.br/graphql")
BRT = timezone(timedelta(hours=-3))

PADRAO = {
    "meta": 12,
    "sort": 2,                # 2 = mais vendidos primeiro (5 = maior comissão traz muito item sem venda)               # quantas ofertas da Shopee manter ativas
    "novas_por_dia": 6,       # no máximo quantas entram por execução
    "nota_min": 4.6,
    "desconto_min": 15,       # %
    "vendas_min": 100,
    "comissao_extra_min": 0.02,  # 2% de comissão extra do vendedor, no mínimo
    "dias_min_restantes": 2,  # não pega oferta cuja comissão extra acaba em menos de 2 dias
    "sobe_max": 0.3,          # sai se o preço subir mais de 30% sobre o anunciado
    "bloqueio": ["réplica", "replica", "primeira linha", "1ª linha", "inspired", "inspirado", "similar",
                 "disney", "marvel", "barbie", "stitch", "pokemon", "pokémon", "hello kitty", "sexy", "erótico", "erotico"],
    "termos": {  # a 1ª palavra do termo precisa estar no nome do produto
        "Esporte e ciclismo": {
            "bicicleta acessorios": "Acessórios para bike",
            "farol bike usb": "Ciclocomputador, GPS e luzes",
            "bermuda ciclismo": "Roupas de ciclismo",
            "garrafa termica academia": "Hidratação e suplementos",
            "luva academia": "Corrida e academia",
            "ferramenta bike kit": "Ferramentas e manutenção",
        },
        "Calçados e roupas": {
            "tenis masculino": "Tênis",
            "tenis feminino": "Tênis",
            "mochila": "Bolsas e mochilas",
            "camiseta dry fit": "Roupas",
            "sandalia feminina": "Sapatos e sandálias",
        },
        "Beleza": {
            "serum facial": "Pele e skincare",
            "maquiagem": "Maquiagem",
            "perfume": "Perfumes",
            "cabelo tratamento": "Cabelo",
            "barbeador": "Barbear e cuidados masculinos",
        },
    },
}

CAMPOS = ("itemId shopId productName shopName imageUrl productLink offerLink priceMin priceMax "
          "priceDiscountRate ratingStar sales commissionRate sellerCommissionRate shopeeCommissionRate "
          "periodStartTime periodEndTime")


class SemCredencial(Exception):
    pass


def agora():
    return int(time.time())


def hoje():
    return datetime.now(BRT).strftime("%d/%m/%Y")


def num(v, padrao=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return padrao


def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


# ---------------------------------------------------------------- API
def gql(query, variables=None, tentativas=4):
    """Chama a API. O erro 10000 (System Error) da Shopee é passageiro: tenta de novo com espera."""
    for i in range(tentativas):
        try:
            return _gql(query, variables)
        except RuntimeError as e:
            if "10000" not in str(e) or i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def _gql(query, variables=None):
    import requests

    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_SECRET", "").strip()
    if not app_id or not secret:
        raise SemCredencial("SHOPEE_APP_ID / SHOPEE_SECRET não configurados")
    payload = json.dumps({"query": query, "variables": variables or {}}, separators=(",", ":"))
    ts = str(agora())
    assinatura = hashlib.sha256((app_id + ts + payload + secret).encode("utf-8")).hexdigest()
    headers = {"Content-Type": "application/json",
               "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={assinatura}"}
    r = requests.post(API, data=payload.encode("utf-8"), headers=headers, timeout=30)
    resp = r.json()
    if resp.get("errors"):
        raise RuntimeError(f"API Shopee recusou: {resp['errors']}")
    return resp["data"]


def offers(**args):
    """productOfferV2. Se a API não aceitar algum argumento opcional, tenta de novo sem ele."""
    opcionais = ["isAMSOffer", "sortType"]
    while True:
        tipos = {"keyword": "String", "itemId": "Int64", "shopId": "Int64", "sortType": "Int",
                 "page": "Int", "limit": "Int", "isAMSOffer": "Boolean"}
        usados = {k: v for k, v in args.items() if v is not None and not k.startswith("_")}
        decl = ", ".join(f"${k}: {tipos[k]}" for k in usados)
        uso = ", ".join(f"{k}: ${k}" for k in usados)
        q = f"query({decl}) {{ productOfferV2({uso}) {{ nodes {{ {CAMPOS} }} pageInfo {{ hasNextPage }} }} }}"
        try:
            return gql(q, usados)["productOfferV2"]["nodes"] or []
        except RuntimeError as e:
            # erro 10000 persistente numa busca: tenta outra ordem/tamanho de página
            if "10000" in str(e) and "keyword" in args and not args.get("_alt"):
                for sort, lim in ((1, 20), (5, 20), (2, 10)):
                    try:
                        print(f"  erro 10000, tentando sortType={sort} limit={lim}")
                        return offers(**dict(args, sortType=sort, limit=lim, _alt=True))
                    except RuntimeError:
                        continue
            tirar = next((o for o in opcionais if o in args and o in str(e)), None)
            if not tirar:
                raise
            print(f"  API não aceitou '{tirar}', tentando sem ele")
            args.pop(tirar)


# ---------------------------------------------------------------- regras
def cfg_shopee(db):
    c = dict(PADRAO)
    c.update(db.get("cfg", {}).get("shopee", {}))
    return c


def motivo_recusa(n, c, ids_usados):
    """Devolve por que o item não serve, ou '' se serve."""
    nome = (n.get("productName") or "").lower()
    extra = num(n.get("sellerCommissionRate"))
    fim = int(num(n.get("periodEndTime")))
    if str(n.get("itemId")) in ids_usados:
        return "já cadastrado"
    if extra < c["comissao_extra_min"]:
        return f"sem comissão extra ({extra:.0%})"
    if fim and fim < agora() + c["dias_min_restantes"] * 86400:
        return "comissão extra acaba logo"
    if num(n.get("ratingStar")) < c["nota_min"]:
        return "nota baixa"
    if num(n.get("priceDiscountRate")) < c["desconto_min"]:
        return "desconto pequeno"
    if num(n.get("sales")) < c["vendas_min"]:
        return "poucas vendas"
    if not n.get("offerLink") or not n.get("imageUrl") or num(n.get("priceMin")) <= 0:
        return "faltam dados"
    if any(re.search(r"(?<!\w)" + re.escape(b) + r"(?!\w)", nome) for b in c["bloqueio"]):
        return "palavra bloqueada"
    return ""


def titulo_curto(nome, maximo=70):
    nome = re.sub(r"[\[\(【].*?[\]\)】]", " ", nome)          # tira [PROMOÇÃO], (envio imediato) etc.
    nome = re.sub(r"\s+", " ", nome).strip(" -|,")
    if len(nome) <= maximo:
        return nome
    corte = nome[:maximo].rsplit(" ", 1)[0]
    return corte.rstrip(" -|,")


def br(v):
    return f"{v:.1f}".replace(".", ",")


def precos(n):
    preco = round(num(n.get("priceMin")), 2)
    d = num(n.get("priceDiscountRate"))
    antigo = round(preco / (1 - d / 100), 2) if 0 < d < 95 else None
    return preco, antigo


def novo_produto(n, nicho, cat, prox_id, slugs):
    preco, antigo = precos(n)
    titulo = titulo_curto(n["productName"])
    sl = slugify(titulo) or f"shopee-{n['itemId']}"
    if sl in slugs:
        sl = f"{sl}-{n['itemId']}"
    vendas = int(num(n.get("sales")))
    pros = [f"Nota {br(num(n.get('ratingStar')))} na Shopee",
            f"Mais de {vendas:,} vendidos".replace(",", ".") if vendas >= 1000 else f"{vendas} vendidos",
            f"Loja: {n.get('shopName')}" if n.get("shopName") else ""]
    return {
        "id": f"sp{prox_id}",
        "slug": sl,
        "link": n["offerLink"],
        "titulo": titulo,
        "preco": preco,
        "antigo": antigo,
        "preco_ref": preco,
        "cat": cat,
        "img": n["imageUrl"],
        "desc": f"{cat} na Shopee com {int(num(n.get('priceDiscountRate')))}% de desconto sobre o preço anterior.",
        "pros": "\n".join(x for x in pros if x),
        "contras": "Preço da Shopee pode variar por cor ou tamanho: confira a opção escolhida antes de pagar.",
        "cupom": "",
        "dest": False,
        "data": hoje(),
        "criado": int(time.time() * 1000),
        "ativo": True,
        "nicho": nicho,
        "loja": "Shopee",
        "frete": False,
        "url_loja": n.get("productLink", ""),
        "origem": f"shopee: comissão extra {num(n.get('sellerCommissionRate')):.0%}",
        "sp_item": str(n["itemId"]),
        "sp_shop": str(n["shopId"]),
        "sp_comissao": round(num(n.get("commissionRate")), 4),
        "sp_extra": round(num(n.get("sellerCommissionRate")), 4),
        "sp_fim": int(num(n.get("periodEndTime"))),
    }


# ---------------------------------------------------------------- conferir
def conferir(p, c=None):
    """Confere uma oferta da Shopee. Devolve texto do que mudou. Sem credencial: não mexe."""
    c = c or PADRAO
    try:
        nodes = offers(itemId=int(p["sp_item"]), shopId=int(p["sp_shop"]), limit=1)
    except SemCredencial:
        return "não conferido (sem credencial da Shopee)"
    except Exception as e:
        return f"não conferido ({e})"
    n = next((x for x in nodes if str(x.get("itemId")) == str(p["sp_item"])), None)
    if not n:
        p["ativo"] = False
        return "SAIU: item não aparece mais na API de afiliados"
    extra = num(n.get("sellerCommissionRate"))
    fim = int(num(n.get("periodEndTime")))
    preco, antigo = precos(n)
    p["sp_comissao"], p["sp_extra"], p["sp_fim"] = num(n.get("commissionRate")), extra, fim
    if n.get("offerLink"):
        p["link"] = n["offerLink"]
    if fim and fim < agora():
        p["ativo"] = False
        return "SAIU: acabou o período da comissão extra"
    if extra <= 0:
        p["ativo"] = False
        return "SAIU: comissão extra encerrada"
    ref = num(p.get("preco_ref") or p.get("preco"))
    if ref and preco > ref * (1 + c["sobe_max"]):
        p["ativo"] = False
        return f"SAIU: preço subiu para {preco:.2f} (era {ref:.2f})"
    if num(n.get("priceDiscountRate")) < c["desconto_min"] / 2:
        p["ativo"] = False
        return "SAIU: desconto acabou"
    mud = "ok" if abs(preco - num(p.get("preco"))) < 0.01 else f"preço {num(p.get('preco')):.2f} -> {preco:.2f}"
    p["preco"], p["antigo"], p["ativo"], p["data"] = preco, antigo, True, hoje()
    return mud


# ---------------------------------------------------------------- buscar
def buscar_novas(db, c, quantas):
    if quantas <= 0:
        return []
    produtos = db["produtos"]
    ids_usados = {p.get("sp_item") for p in produtos if p.get("sp_item")}
    slugs = {p.get("slug") for p in produtos}
    prox = max([int(p["id"][2:]) for p in produtos if re.fullmatch(r"sp\d+", p.get("id", ""))] + [0]) + 1
    ativos_por_nicho = {}
    for p in produtos:
        if p.get("loja") == "Shopee" and p.get("ativo", True):
            ativos_por_nicho[p["nicho"]] = ativos_por_nicho.get(p["nicho"], 0) + 1

    # candidatos por nicho: varre os termos e ordena por comissão extra, depois vendas
    candidatos = {}
    dia = datetime.now(BRT).timetuple().tm_yday
    for nicho, termos in c["termos"].items():
        lista = list(termos.items())
        lista = lista[dia % len(lista):] + lista[:dia % len(lista)]  # roda os termos a cada dia
        achados = []
        for termo, cat in lista[:3]:
            try:
                nodes = offers(keyword=termo, sortType=c["sort"], isAMSOffer=True, page=1, limit=50)
            except SemCredencial:
                raise
            except Exception as e:
                print(f"  busca '{termo}' falhou: {e}")
                continue
            chave = slugify(termo.split()[0])
            for n in nodes:
                if chave not in slugify(n.get("productName") or "").split("-"):
                    continue  # a busca da Shopee traz muito item de outro assunto
                if not motivo_recusa(n, c, ids_usados):
                    achados.append((n, cat))
            time.sleep(1)
        achados.sort(key=lambda x: (-num(x[0].get("sellerCommissionRate")), -num(x[0].get("sales"))))
        candidatos[nicho] = achados
        print(f"  {nicho}: {len(achados)} itens com comissão extra que passam nos filtros")

    novos = []
    # entra primeiro o nicho com menos ofertas da Shopee ativas
    while len(novos) < quantas and any(candidatos.values()):
        nicho = min((n for n in candidatos if candidatos[n]), key=lambda n: ativos_por_nicho.get(n, 0))
        lista = candidatos[nicho]
        ja = {p["cat"] for p in novos if p["nicho"] == nicho}
        i = next((k for k, (_, ct) in enumerate(lista) if ct not in ja), 0)  # varia a categoria
        n, cat = lista.pop(i)
        if str(n["itemId"]) in ids_usados:
            continue
        p = novo_produto(n, nicho, cat, prox, slugs)
        prox += 1
        ids_usados.add(p["sp_item"])
        slugs.add(p["slug"])
        ativos_por_nicho[nicho] = ativos_por_nicho.get(nicho, 0) + 1
        novos.append(p)
    return novos


def garantir_cfg(db, c):
    cfg = db.setdefault("cfg", {})
    for nicho, termos in c["termos"].items():
        for cat in termos.values():
            if cat not in cfg.setdefault("cats", []):
                cfg["cats"].append(cat)
            nichos = cfg.setdefault("nichos", {})
            if cat not in nichos.setdefault(nicho, []):
                nichos[nicho].append(cat)


def teste(termo):
    for n in offers(keyword=termo, sortType=int(os.environ.get("SORT", "2")), isAMSOffer=True, page=1, limit=50):
        print(f"{n.get('itemId')} | extra {num(n.get('sellerCommissionRate')):.0%} | total {num(n.get('commissionRate')):.0%} | "
              f"R$ {n.get('priceMin')} | -{n.get('priceDiscountRate')}% | nota {n.get('ratingStar')} | {n.get('sales')} vendas | "
              f"fim {datetime.fromtimestamp(int(num(n.get('periodEndTime'))), BRT):%d/%m} | {n.get('productName', '')[:60]}"
              f" | {motivo_recusa(n, PADRAO, set()) or 'SERVE'}")


def itens(lista):
    """Mostra os dados crus de itens escolhidos à mão ("loja.item,loja.item"). Não grava nada."""
    for par in lista.replace(" ", "").split(","):
        loja, item = par.split(".")
        try:
            nodes = None
            for forma, f in (("texto", str), ("número", int)):
                for args in ({"itemId": f(item), "shopId": f(loja), "limit": 1}, {"itemId": f(item), "limit": 1}):
                    if nodes is None:
                        try:
                            nodes = offers(**args)
                        except RuntimeError as e:
                            print(f"  {forma} {list(args)}: {str(e)[:90]}")
                if nodes is None:
                    try:  # valor escrito direto na pergunta, sem variável
                        nodes = gql(f"{{ productOfferV2(itemId: {item}, shopId: {loja}, limit: 1) {{ nodes {{ {CAMPOS} }} }} }}")["productOfferV2"]["nodes"]
                        print("  direto na pergunta: OK")
                    except RuntimeError as e:
                        print(f"  direto: {str(e)[:90]}")
            nodes = nodes or []
            print("ITEM " + (json.dumps(nodes[0], ensure_ascii=False) if nodes else f"{par} sem oferta de afiliado"))
        except Exception as e:
            print(f"ITEM {par} erro: {e}")
        time.sleep(1)


def diag(termo):
    """Descobre quais argumentos e campos a API aceita (cada pergunta isolada)."""
    def tenta(nome, args, campos):
        tipos = {"keyword": "String", "sortType": "Int", "page": "Int", "limit": "Int", "isAMSOffer": "Boolean",
                 "listType": "Int", "isKeySeller": "Boolean"}
        decl = ", ".join(f"${k}: {tipos[k]}" for k in args)
        uso = ", ".join(f"{k}: ${k}" for k in args)
        q = f"query({decl}) {{ productOfferV2({uso}) {{ nodes {{ {campos} }} }} }}"
        try:
            ns = gql(q, args)["productOfferV2"]["nodes"] or []
            print(f"OK   {nome}: {len(ns)} itens", json.dumps(ns[:1], ensure_ascii=False)[:300])
        except Exception as e:
            print(f"ERRO {nome}: {str(e)[:200]}")
        time.sleep(1)
    base = {"keyword": termo, "limit": 5}
    tenta("mínimo", base, "itemId productName")
    tenta("sem variáveis de página", {"keyword": termo}, "itemId productName")
    for extra in [{"page": 1}, {"sortType": 2}, {"sortType": 5}, {"isAMSOffer": True}, {"listType": 0}]:
        tenta(f"+{list(extra)[0]}={list(extra.values())[0]}", dict(base, **extra), "itemId productName")
    for campo in CAMPOS.split():
        tenta(f"campo {campo}", base, f"itemId {campo}")


def main():
    if "--diag" in sys.argv:
        diag(sys.argv[sys.argv.index("--diag") + 1])
        return
    if "--itens" in sys.argv:
        itens(sys.argv[sys.argv.index("--itens") + 1])
        return
    if "--teste" in sys.argv:
        teste(sys.argv[sys.argv.index("--teste") + 1])
        return
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    c = cfg_shopee(db)
    linhas = [f"## Shopee ({hoje()})", ""]
    try:
        for p in db["produtos"]:
            if p.get("loja") == "Shopee" and p.get("ativo", True) and p.get("sp_item"):
                res = conferir(p, c)
                if res.startswith("não conferido (sem credencial"):
                    raise SemCredencial(res)
                print(p["titulo"], "->", res)
                linhas.append(f"- {p['titulo']}: {res}")
                time.sleep(1)
        novos = []
        if "--so-conferir" not in sys.argv:
            ativos = sum(1 for p in db["produtos"] if p.get("loja") == "Shopee" and p.get("ativo", True))
            faltam = min(c["meta"] - ativos, c["novas_por_dia"])
            print(f"Shopee ativas: {ativos} de {c['meta']}. Buscando {max(faltam, 0)} novas.")
            novos = buscar_novas(db, c, faltam)
            if novos:
                garantir_cfg(db, c)
                db["produtos"].extend(novos)
            linhas += ["", f"**Novas: {len(novos)}**"] + [f"- {p['titulo']} ({p['nicho']}, {p['origem']})" for p in novos]
    except SemCredencial as e:
        msg = (f"{e}. Para ligar a Shopee: gere AppID e Senha em https://affiliate.shopee.com.br/open_api "
               "e salve como segredos SHOPEE_APP_ID e SHOPEE_SECRET no GitHub.")
        print(msg)
        linhas.append(msg)
        db = None
    if db is not None and "--seco" in sys.argv:
        print("(--seco: nada gravado)")
    elif db is not None:
        OFERTAS.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
        ativos = sum(1 for p in db["produtos"] if p.get("loja") == "Shopee" and p.get("ativo", True))
        linhas += ["", f"**Ofertas da Shopee ativas: {ativos}**"]
    resumo = "\n".join(linhas)
    print(resumo)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(resumo, encoding="utf-8")


if __name__ == "__main__":
    main()
