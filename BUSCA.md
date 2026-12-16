# Busca de ofertas novas (roda dia sim, dia não, 20h de Brasília)

Objetivo: colocar até 6 ofertas novas POR NICHO ("Esporte e ciclismo" e "Calçados e roupas") em `ofertas.json`, com link de afiliado oficial.
O robô do Telegram e o site pegam as novas sozinhos depois do push.

## Regras
- Só use o Chrome do Marcelo (ferramentas Claude in Chrome). Ele já está logado no Mercado Livre lá.
  Se o Chrome não responder ou não estiver logado no ML, pare sem mudar nada e avise (notificação).
- Nunca compre, nunca mude configuração da conta, nunca poste no Telegram direto, nunca digite senha.
- Link de afiliado: só o gerado no Gerador de links oficial (https://www.mercadolivre.com.br/afiliados/linkbuilder). Saída no formato https://meli.la/...
- Etiqueta: a padrão (mmotac).

## Passos
1. Clone `mmotaca/pedal-em-oferta` (anexe com add_repo, acesso push) e leia `ofertas.json`.
2. No Chrome, abra uma aba nova e busque (fetch dentro da página ou navegação) em:
   - https://lista.mercadolivre.com.br/esportes-fitness/ciclismo/_Discount_10-100_NoIndex_True
   - a mesma com `_Desde_49`, `_Desde_97`, `_Desde_145` no fim (páginas 2 a 4)
   - Calçados e roupas: https://lista.mercadolivre.com.br/calcados-roupas-bolsas/_Discount_25-100_NoIndex_True (+ `_Desde_49`, `_Desde_97`, `_Desde_145` antes de `_Discount`)
   Dica: navegue até lista.mercadolivre.com.br e faça fetch das páginas de lá (mesma origem). Cupom fica em `.poly-price__discount-complement`
   ("com Cupom" = preço já com cupom; "R$ X OFF com Cupom" = cupom à parte). Nota em `.poly-component__review-compacted`.
   Filtre cards `.poly-card` que tenham "com Cupom" (prioridade) ou desconto de 25% ou mais.
   Ignore anúncios patrocinados ("Patrocinado"), produtos já em `ofertas.json` (compare título e foto) e itens sem avaliação.
3. Reconfira as ofertas que já estão em `ofertas.json` (a conferência diária do GitHub não enxerga cupom, porque não está logada):
   para cada uma que aparecer nos resultados, atualize `preco`, `antigo` e `cupom` com o que o card mostra logado.
   Se não aparecer, abra a página do produto logado e confira; se o cupom acabou, `cupom` = "" e `preco` = preço atual.
4. Escolha até 6 por nicho, variando categoria (nota 4,5 ou mais). Evite produtos de personagens/licenciados. Gere os links em bloco no Gerador de links (uma URL de produto por linha; a saída mantém a ordem).
5. Para cada um, acrescente em `produtos` no `ofertas.json`, no mesmo formato dos existentes:
   `id` (ml + próximo número livre), `slug`, `link` (meli.la), `titulo` (curto, em português),
   `preco` (preço com desconto), `antigo` (preço riscado), `preco_ref` (= preco), `cat` (uma de `cfg.cats`),
   `img` (URL da foto do card, mlstatic), `desc` (1 frase), `pros` (2-3 linhas separadas por \n),
   `contras` ("Preço com cupom: ative o cupom na página do anúncio antes de comprar." se tiver cupom, senão ""),
   `cupom` ("ative no anúncio" se tiver cupom, senão ""), `dest` false, `data` (dd/mm/aaaa de hoje),
   `criado` (timestamp ms), `ativo` true, `nicho` ("Esporte e ciclismo" ou "Calçados e roupas"), `loja` "Mercado Livre",
   `frete` true se o card diz frete grátis, `url_ml` (URL do anúncio).
   Se o cupom é "R$ X OFF" à parte, `contras` = "Cupom de desconto à parte: ative no anúncio antes de comprar (pode ter valor mínimo)."
6. Apague de `produtos` os que estão com `"ativo": false` há mais de 7 dias (campo `data`), para a lista não crescer sem fim.
7. Rode `python3 gerar_vale.py` e `python3 gerar_site.py` para conferir que não quebrou (não commite `vale/` nem `site/`).
8. `git pull --rebase` e depois commit + push em `main` com a mensagem "Ofertas novas dd/mm".
9. Termine com um resumo curto: quantas entraram (com título e preço) e quantas saíram.
