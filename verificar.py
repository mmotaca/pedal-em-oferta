"""Confere no Mercado Livre se cada oferta continua valendo (preço, desconto, cupom, anúncio ativo).

Roda 1x por dia no GitHub Actions (verificar.yml) e também antes de cada postagem (postar.py).
Lê a página do link de afiliado (meli.la), que mostra o produto em destaque com o preço atual.
- Anúncio sumiu/pausado  -> ativo = False (sai do site e do robô)
- Preço/desconto/cupom   -> atualiza
- Página não carregou     -> não mexe (tenta de novo no dia seguinte)
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from postar import brl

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


def aplicar(p, c):
    """Atualiza o produto p com o resultado c. Devolve texto do que mudou."""
    if c is None:
        return "não conferido (página não carregou)"
    if not c["ativo"]:
        p["ativo"] = False
        return "SAIU: anúncio indisponível"
    mud = []
    if abs(float(p.get("preco") or 0) - c["preco"]) > 0.009:
        mud.append(f"preço {p.get('preco')} -> {c['preco']}")
    p["preco"] = c["preco"]
    p["antigo"] = c["antigo"] if c["antigo"] and c["antigo"] > c["preco"] else None
    if bool(p.get("cupom")) != bool(c["cupom"]):
        mud.append("cupom " + ("entrou" if c["cupom"] else "acabou"))
    p["cupom"] = c["cupom"]
    if not p.get("cupom"):
        p["contras"] = ""
    pct = round((1 - c["preco"] / c["antigo"]) * 100) if p["antigo"] else 0
    ref = float(p.setdefault("preco_ref", c["preco"]))  # preço de quando a oferta foi escolhida
    mais_barato = c["preco"] <= ref * 1.05
    p["ativo"] = pct >= DESCONTO_MINIMO or bool(c["cupom"]) or mais_barato
    if not p["ativo"]:
        mud.append(f"SAIU: subiu para {brl(c['preco'])} (era {brl(ref)}) e desconto de só {pct}%")
    p["data"] = hoje()
    return ", ".join(mud) or "ok, sem mudança"


def main():
    db = json.loads(OFERTAS.read_text(encoding="utf-8"))
    linhas = [f"## Conferência das ofertas ({hoje()})", ""]
    for p in db["produtos"]:
        if p.get("ativo") is False and "--todas" not in sys.argv:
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
