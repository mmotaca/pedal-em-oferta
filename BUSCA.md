# Busca de ofertas novas (roda todo dia, 20h de Brasília)

Objetivo: colocar de 4 a 6 ofertas novas por dia em `ofertas.json` (cerca de 2 por nicho: "Esporte e ciclismo", "Calçados e roupas" e "Beleza"), com link de afiliado oficial.
Prioridade na escolha: 1) produto ligado a uma tendência real do nicho, 2) produto que os concorrentes estão destacando, 3) cupom, 4) maior desconto.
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
   - Beleza: https://lista.mercadolivre.com.br/beleza-cuidado-pessoal/_Discount_25-100_NoIndex_True (+ `_Desde_49`, `_Desde_97`, `_Desde_145` antes de `_Discount`)
   - Prioridades: leia `PRIORIDADES.md` (feito pelo relatório de domingo) e busque primeiro esses termos.
   - Tendências: abra https://tendencias.mercadolivre.com.br/ (e a página da categoria de cada nicho lá) e anote os termos em alta que combinam com os nichos.
     Para cada termo que combinar, busque também https://lista.mercadolivre.com.br/<termo-com-hifens>_Discount_10-100_NoIndex_True.
     Só use tendência com ligação real ao nicho; ignore o resto.
   - Concorrentes (WebFetch, sem login): https://www.promobit.com.br/cupons/loja/mercado-livre/ e https://www.pelando.com.br/cupons-de-descontos/mercado-livre (se abrir).
     Anote produtos dos nossos nichos que eles destacam e procure o mesmo anúncio (ou equivalente) no ML. Nunca copie texto deles.
   Dica: navegue até lista.mercadolivre.com.br e faça fetch das páginas de lá (mesma origem). Cupom fica em `.poly-price__discount-complement`
   ("com Cupom" = preço já com cupom; "R$ X OFF com Cupom" = cupom à parte). Nota em `.poly-component__review-compacted`.
   Filtre cards `.poly-card` que tenham "com Cupom" (prioridade) ou desconto de 25% ou mais.
   Ignore anúncios patrocinados ("Patrocinado"), produtos já em `ofertas.json` (compare título e foto) e itens sem avaliação.
3. Reconfira as ofertas que já estão em `ofertas.json` (a conferência diária do GitHub não enxerga cupom, porque não está logada):
   para cada uma que aparecer nos resultados, atualize `preco`, `antigo` e `cupom` com o que o card mostra logado.
   Se não aparecer, abra a página do produto logado e confira; se o cupom acabou, `cupom` = "" e `preco` = preço atual.
4. Escolha de 4 a 6 no total (cerca de 2 por nicho), variando categoria (nota 4,5 ou mais), seguindo a prioridade do topo. Evite produtos de personagens/licenciados. Gere os links em bloco no Gerador de links (uma URL de produto por linha; a saída mantém a ordem).
5. Para cada um, acrescente em `produtos` no `ofertas.json`, no mesmo formato dos existentes:
   `id` (ml + próximo número livre), `slug`, `link` (meli.la), `titulo` (curto, em português),
   `preco` (preço com desconto), `antigo` (preço riscado), `preco_ref` (= preco), `cat` (uma de `cfg.cats`),
   `img` (URL da foto do card, mlstatic), `desc` (1 frase), `pros` (2-3 linhas separadas por \n),
   `contras` ("Preço com cupom: ative o cupom na página do anúncio antes de comprar." se tiver cupom, senão ""),
   `cupom` ("ative no anúncio" se tiver cupom, senão ""), `dest` false, `data` (dd/mm/aaaa de hoje),
   `criado` (timestamp ms), `ativo` true, `nicho` ("Esporte e ciclismo", "Calçados e roupas" ou "Beleza"), `loja` "Mercado Livre",
   `frete` true se o card diz frete grátis, `url_ml` (URL do anúncio), `origem` ("tendência: <termo>", "concorrente: <site>" ou "busca").
   Se o cupom é "R$ X OFF" à parte, `contras` = "Cupom de desconto à parte: ative no anúncio antes de comprar (pode ter valor mínimo)."
6. Apague de `produtos` os que estão com `"ativo": false` há mais de 60 dias (campo `data`). Até lá a página da oferta fica no ar como "Oferta encerrada" (bom para o Google).
7. Rode `python3 gerar_vale.py` e `python3 gerar_site.py` para conferir que não quebrou (não commite `vale/` nem `site/`).
8. `git pull --rebase` e depois commit + push em `main` com a mensagem "Ofertas novas dd/mm".
   Antes, acrescente em `cfg.cats` as categorias novas de Beleza se precisar (ex.: "Cabelo", "Pele", "Maquiagem", "Perfumes").
9. Termine com um resumo curto: quantas entraram (título, preço e origem), as tendências usadas e quantas saíram.

## Amazon (loja "Amazon", tag valeocupom-20)
Faça junto com a busca do ML, pelo mesmo Chrome (a Amazon não abre pelo servidor nem pelo navegador do app). Não precisa estar logado.
- Até 2 por dia (máximo 12 ativas da Amazon), nos nichos do site. Fontes, nesta ordem:
  https://www.amazon.com.br/deals (Ofertas do Dia), https://www.amazon.com.br/gp/bestsellers/sports ,
  https://www.amazon.com.br/gp/bestsellers/beauty e https://www.amazon.com.br/gp/bestsellers/fashion .
- Critério: nota 4,3+ com 500+ avaliações, vendido ou entregue pela Amazon (ou Prime), sem "Patrocinado", sem produto de personagem.
- REGRA DA AMAZON: sem API, o site não pode mostrar preço nem foto da Amazon. Então:
  `preco` = null, `antigo` = null, `img` = "", `cupom` = "", e nada de preço ou % no `titulo`, `desc`, `pros` ou `contras`.
- Campos: `id` (az + próximo número livre), `slug`, `titulo` (curto, em português), `link` = `https://www.amazon.com.br/dp/<ASIN>?tag=valeocupom-20`
  (sempre esse formato; nunca amzn.to nem outro encurtador), `asin`, `cat` (uma de `cfg.cats`), `nicho`, `loja` "Amazon",
  `desc` (1 frase, por que vale), `pros` (2-3 linhas: nota, nº de avaliações, "Mais vendido em X" se for), `contras`
  ("Confira o preço e o vendedor na página da Amazon antes de comprar."), `frete` true se for Prime, `dest` false, `data`, `criado`, `ativo` true,
  `origem` ("amazon: ofertas do dia" ou "amazon: mais vendidos <categoria>").
- Quando `cfg.amazon_api` existir (API liberada com 10 vendas em 30 dias), esta seção muda: preço e foto passam a vir da API.

