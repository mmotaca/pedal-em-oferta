import json, os, time, arte, facebook as f
from verificar import checar
os.makedirs("kit", exist_ok=True)
db=json.load(open("ofertas.json")); out={}
ps=[p for p in db["produtos"] if p.get("ativo",True) and p.get("loja")!="Amazon" and p.get("preco") and (p.get("cat") in ("Ar e ventilação","Verão e piscina","Acessórios para bike","Pele e skincare","Ciclocomputador, GPS e luzes"))]
for p in ps:
    c=checar(p["link"]); q=f.preco_confirmado(p,c); out[p["id"]]=dict(titulo=p["titulo"],cat=p["cat"],lista=p["preco"],publico=c,ok=bool(q),q=q and [q["preco"],q["antigo"]])
    if q:
        foto=arte.foto_produto(q)
        if foto: open(f"kit/{p['id']}.jpg","wb").write(arte.gerar(q,foto,rodape="Oferta conferida"))
    time.sleep(1)
json.dump(out,open("kit/r.json","w"),ensure_ascii=False,indent=1)
