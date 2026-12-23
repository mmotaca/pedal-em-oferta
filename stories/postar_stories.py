"""Publica no Instagram, em ordem, os stories de stories/destaques/ (usados nos destaques do perfil).

Primeiro prepara todas as imagens na Meta; só publica se todas forem aceitas.
stories/historico.json guarda o que já saiu, para nunca publicar o mesmo story duas vezes.
A API não cria destaques: isso é feito no celular.
"""
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import instagram as ig  # noqa: E402

HIST = RAIZ / "stories" / "historico.json"


def main():
    hist = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else {}
    nomes = [f.name for f in sorted((RAIZ / "stories" / "destaques").glob("*.jpg")) if f.name not in hist]
    if not nomes:
        print("Todos os stories já foram publicados.")
        return
    ig.escolher_api()
    conta = ig.conta_ig()
    sha = os.environ["GITHUB_SHA"]
    prontos = []
    for n in nomes:
        url = f"https://raw.githubusercontent.com/{ig.REPO}/{sha}/stories/destaques/{n}"
        cont = ig.api("POST", f"{conta}/media", media_type="STORIES", image_url=url)["id"]
        ig.esperar(cont)
        prontos.append((n, cont))
        print("Preparado:", n)
    for n, cont in prontos:
        pub = ig.api("POST", f"{conta}/media_publish", creation_id=cont)["id"]
        hist[n] = pub
        HIST.write_text(json.dumps(hist, indent=1), encoding="utf-8")
        print("Publicado:", n, pub)
        time.sleep(5)
    no_ar = ig.api("GET", f"{conta}/stories", fields="id,timestamp,permalink").get("data", [])
    print("Stories no ar agora:", len(no_ar))
    for s in no_ar:
        print(s.get("id"), s.get("timestamp"), s.get("permalink"))


if __name__ == "__main__":
    main()
