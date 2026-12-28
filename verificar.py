"""Confere no Mercado Livre se cada oferta continua valendo (preço, desconto, cupom, anúncio ativo).

Roda 1x por dia no GitHub Actions (verificar.yml) e também antes de cada postagem (postar.py).
Lê a página do link de afiliado (meli.la), que mostra o produto em destaque com o preço atual.
- Anúncio sumiu/pausado  -> ativo = False (sai do site e do robô)
- Preço e preço riscado   -> atualiza, para cima e para baixo (preço com cupom: só na revisão logada)
- Página não carregou     -> não mexe (tenta de novo no dia seguinte)
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from postar import brl, desconto

BASE = Path(__file__).resolve().parent
OFERTAS = BASE / "ofertas.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DESCONTO_MINIMO = 10  # abaixo disso a oferta não vale a pena divulgar


def hoje():
    return datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y")


def checar(link):
    """Devolve dict com preco/antigo/desconto/cupom, ou {'ativo': False}, ou None se não deu para conferir."""
    import requests

    try:
        r = requests.get(link, headers={"User-Agent": UA, "Accept-Language": "pt-BR"}, timeout=30)
    except Exception as e:
        print("  erro de rede:", e)
        return None
    s = r.text
    if r.status_code != 200 or "og:title" not in s:
        print("  página não carregou:", r.status_code)
        return None
    i = s.find("card-featured")
    fim = s.find('"isRecommendationList":false', i)
    bloco = s[i:fim] if i >= 0 and fim > i else ""
    preco = re.search(r'"current_price":\{"value":([\d.]+)', bloco)
    if not preco:
        return {"ativo": False}
    antigo = re.search(r'"previous_price":\{"value":([\d.]+)', bloco)
    rotulo = re.search(r'"discount_label":\{"text":"([^"]*)"', bloco)
    rotulo = rotulo.group(1) if rotulo else ""
    return {
        "ativo": True,
        "preco": float(preco.group(1)),
        "antigo": float(antigo.group(1)) if antigo else None,
        "cupom": "ative no anúncio" if "cupom" in rotulo.lower() else "",
        "rotulo": rotulo,
    }


def acertar_textos(p):
    """Deixa a porcentagem e o "por menos de R$" de desc, pros e contras iguais ao preço de hoje."""
    d = desconto(p)
    preco = float(p.get("preco") or 0)

    def teto(m):
        valor = float(m[2].replace(".", "").replace(",", "."))
        if not preco or preco < valor:
            return m[0]
        return m[1] + f"{int(preco // 10 + 1) * 10:,}".replace(",", ".")

    for campo in ("desc", "pros", "contras"):
        t = p.get(campo) or ""
        if d >= DESCONTO_MINIMO:
            t = re.sub(r" ?(?:Desconto|O desconto é) pequeno[^.]*\.", "", t).strip()
        if d:
            t = re.sub(r"\b\d+%(?= (?:de desconto|mais barat|abaixo do preço))", f"{d}%", t)
            t = re.sub(r"(\b[Dd]esconto(?: é)?(?: pequeno,?)? (?:de |\())\d+%", lambda m: f"{m[1]}{d}%", t)
        t = re.sub(r"(por menos de R\$ )(\d+(?:\.\d{3})*(?:,\d\d)?)(?![\d.,]*\d| cada)", teto, t)
        if t != (p.get(campo) or ""):
            p[campo] = t


def tirar_valores_velhos(p):
    """O preço mudou: some com os outros valores do aviso (cartão, cupom à parte), que só a revisão logada enxerga."""
    t = p.get("contras") or ""
    t = re.sub(r"(o preço cai) para cerca de R\$ [\d.,]*\d", r"\1 mais um pouco", t)
    t = re.sub(r"; em outros meios,?(?: sai por)? R\$ [\d.,]*\d", "", t)
    t = re.sub(r" ?(?:Em até \d+x|No cartão|Parcelado em \d+x) sai por R\$ [\d.,]*\d\.", "", t)
    t = re.sub(r"R\$ [\d.,]*\d é o preço no Pix; no cartão sai R\$ [\d.,]*\d\.", "Preço no Pix.", t)
    p["contras"] = t.strip()


def aplicar(p, c):
    """Atualiza o produto p com o resultado c. Devolve texto do que mudou.

    O preço do site acompanha o do anúncio para cima e para baixo, com duas exceções que ficam para a revisão logada
    (REVISAO.md), marcadas com p["conferir"]:
    - "Preço com cupom": a página pública não mostra cupom.
    - Página de catálogo (/p/MLB...): tem vários vendedores, e quem aparece muda com o CEP. O GitHub não tem CEP e às vezes
      vê um vendedor mais caro (28/12: LEGO a R$ 185 aqui e R$ 168,90 para quem compra do Brasil).
    """
    if c is None:
        return "não conferido (página não carregou)"
    if not c["ativo"]:
        p["ativo"] = False
        return "SAIU: anúncio indisponível"
    sem_cupom_antes = p.get("preco_sem_cupom")
    p["preco_sem_cupom"] = c["preco"]
    ref = float(p.setdefault("preco_ref", p.get("preco") or c["preco"]))
    atual = float(p.get("preco") or c["preco"])
    mud = []
    if p.get("preco_plano"):  # o card mostra o preço de um plano de troca, não o da compra normal: quem confere é a revisão logada
        return "ativo (preço conferido só na revisão logada)"
    p["ativo"] = True
    # o preço divulgado já inclui o cupom: o público só serve para baixar, ou para avisar que o anúncio mudou
    com_cupom = p.get("cupom") and sem_cupom_antes and atual < float(sem_cupom_antes) - 0.99
    if com_cupom and c["preco"] >= atual - 0.009:
        if abs(c["preco"] - float(sem_cupom_antes)) > 1:
            p["conferir"] = f"sem cupom, o anúncio foi de {brl(sem_cupom_antes)} para {brl(c['preco'])}"
            return f"CONFERIR LOGADO: sem cupom foi de {brl(sem_cupom_antes)} para {brl(c['preco'])}"
        return f"ok com cupom {brl(atual)} (sem cupom: {brl(c['preco'])})"
    tinha_antigo = p.get("antigo")
    catalogo = "/p/MLB" in p.get("url_ml", "")
    if catalogo and (abs(c["preco"] - atual) >= 1 or bool(tinha_antigo) != bool(c["antigo"])):
        p["preco_sem_cupom"] = sem_cupom_antes
        p["conferir"] = f"sem login apareceu {brl(c['preco'])}"
        return f"CONFERIR LOGADO: no site {brl(atual)}, sem login {brl(c['preco'])}"
    p.pop("conferir", None)
    # sem login, valores acima de mil vêm sem os centavos: diferença menor que R$ 1 não é mudança
    if abs(c["preco"] - atual) >= 1:
        mud.append(f"{'baixou' if c['preco'] < atual else 'SUBIU'} de {brl(atual)} para {brl(c['preco'])}")
        p["preco"] = c["preco"]
        tirar_valores_velhos(p)
    antigo = c["antigo"] if c["antigo"] and c["antigo"] > c["preco"] else None
    if bool(antigo) != bool(tinha_antigo) or (antigo and abs(antigo - tinha_antigo) >= 1):
        mud.append(f"preço riscado: {brl(tinha_antigo) if tinha_antigo else 'nenhum'} para {brl(antigo) if antigo else 'nenhum'}")
        p["antigo"] = antigo
    if tinha_antigo and not antigo and not p.get("cupom"):
        p["ativo"] = False
        mud.append("SAIU: acabou o desconto")
    elif c["preco"] >= ref * 1.3 and desconto(p) < DESCONTO_MINIMO and not p.get("cupom"):
        p["ativo"] = False
        mud.append(f"SAIU: subiu para {brl(c['preco'])} (era {brl(ref)})")
    else:
        p["preco_ref"] = p["preco"]
    acertar_textos(p)
    p["data"] = hoje()
    return ", ".join(mud) or f"ok (sem cupom: {brl(c['preco'])})"


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    linhas = [f"## Conferência das ofertas ({hoje()})", ""]
    for p in db["produtos"]:
        if p.get("ativo") is False and "--todas" not in sys.argv:
            continue
        if p.get("loja") in ("Amazon", "Shopee"):  # Amazon: revisão logada; Shopee: API (shopee.py)
            continue
        print(p["titulo"])
        res = aplicar(p, checar(p["link"]))
        print("  ", res)
        linhas.append(f"- {p['titulo']}: {res}")
        time.sleep(2)
    ativos = sum(1 for p in db["produtos"] if p.get("ativo", True))
    linhas += ["", f"**Ofertas ativas: {ativos}**"]
    OFERTAS.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    resumo = "\n".join(linhas)
    print(resumo)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(resumo, encoding="utf-8")


if __name__ == "__main__":
    main()
