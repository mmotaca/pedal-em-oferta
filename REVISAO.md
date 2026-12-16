# Revisão diária de preço e cupom (roda todo dia, 19h de Brasília)

Objetivo: conferir, logado no Mercado Livre, o preço e o cupom de TODAS as ofertas ativas de `ofertas.json`.
A conferência das 6h37 no GitHub não vê cupom (não está logada). Esta revisão corrige isso.
Não busca ofertas novas (isso é o BUSCA.md, dia sim, dia não).

## Regras
- Só use o Chrome do Marcelo (ferramentas Claude in Chrome). Ele já está logado no Mercado Livre lá.
  Se o Chrome não responder ou o ML não estiver logado, pare sem mudar nada e avise em uma frase.
- Nunca compre, nunca adicione ao carrinho, nunca mude configuração da conta, nunca poste no Telegram, nunca digite senha.
- Não troque o `link` (meli.la) de nenhuma oferta.

## Passos
1. Clone `mmotaca/pedal-em-oferta` (add_repo, acesso push) e leia `ofertas.json`.
2. No Chrome, numa aba nova, para cada produto com `"ativo": true`:
   - Ache a página do produto: abra o `link` (meli.la), que mostra o produto em destaque (card "card-featured"),
     e pegue a URL do anúncio (produto.mercadolivre.com.br/... ou www.mercadolivre.com.br/.../p/...).
     Guarde essa URL no campo `url_ml` do produto para as próximas revisões irem direto nela.
   - Na página do anúncio, logado, leia: preço atual, preço riscado, se há cupom ("Cupom", "Aplicar cupom")
     e o preço com cupom quando aparecer, e se o anúncio está pausado/esgotado.
3. Atualize cada produto:
   - Anúncio encerrado, pausado ou sem estoque: `ativo` = false (não apague; o BUSCA.md apaga depois de 7 dias).
   - Tem cupom: `cupom` = "ative no anúncio", `preco` = preço com cupom (se a página mostrar; senão o preço atual),
     `contras` = "Preço com cupom: ative o cupom na página do anúncio antes de comprar."
   - Cupom acabou: `cupom` = "", `contras` = "", `preco` = preço atual.
   - `antigo` = preço riscado (se não houver, deixe o que estava se for maior que `preco`, senão remova o desconto pondo `antigo` = `preco`).
   - `preco_sem_cupom` = preço atual sem cupom. `preco_ref` = `preco`.
   - Se o preço final subiu mais de 30% em relação ao `preco_ref` anterior e não tem cupom, `ativo` = false (deixou de ser oferta).
   - Quando algo mudou, `data` = hoje (dd/mm/aaaa).
4. Não mexa em `dest`, `titulo`, `desc`, `pros`, `img`, `slug`, `id`, `nicho`, `loja`.
5. Rode `python3 gerar_vale.py` para conferir que não quebrou (não commite a pasta `vale/`).
6. Se nada mudou, não faça commit. Se mudou: `git pull --rebase`, commit e push em `main` com a mensagem "Revisão de preços dd/mm".
7. Termine com um resumo curto: quantas conferidas, quantas mudaram de preço (título: antes → depois), cupons que acabaram ou apareceram, e quantas saíram.
