"""Baixa as fotos das ofertas citadas em "carrossel" dos guias para guias/fotos/ (roda no GitHub, que alcança o Mercado Livre)."""
import json
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
ofertas = {p["id"]: p for p in json.loads((AQUI.parent / "ofertas.json").read_text(encoding="utf-8"))["produtos"]}
(AQUI / "fotos").mkdir(exist_ok=True)
for arq in AQUI.glob("*.json"):
    c = json.loads(arq.read_text(encoding="utf-8")).get("carrossel", {})
    for i in c.get("fotos", []) + c.get("extra", []):  # extra: só para conferir a foto da oferta, não entra no carrossel
        if i not in ofertas:  # ilustração feita à mão, já está em guias/fotos/
            continue
        r = requests.get(ofertas[i]["img"], timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        (AQUI / "fotos" / f"{i}.webp").write_bytes(r.content)
        print(i, len(r.content))
