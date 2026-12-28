# Busca de ofertas novas (roda todo dia, 20h de Brasília)

Objetivo: colocar de 4 a 6 ofertas novas por dia em `ofertas.json` (cerca de 2 por nicho: "Esporte e ciclismo", "Calçados e roupas" e "Beleza", e às vezes 1 de "Bebês e brinquedos" de marca conhecida), com link de afiliado oficial.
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
   - GANHOS EXTRAS PRIMEIRO (pedido do Marcelo em 18/12: "tudo que tiver a tag de ganhos extras"): abra https://www.mercadolivre.com.br/afiliados/hub ,
     clique no filtro "Ganhos extras" (botão fica aria-pressed=true) e use a caixa "Busque produtos" (digite e Enter) com termos dos nichos:
     creatina, whey, pré-treino (cat "Hidratação e suplementos"); perfume, kerastase, skincare, protetor solar (Beleza); tênis, nike (Calçados e roupas);
     bicicleta, ciclismo; geladeira, fogão, air fryer, lava e seca (nicho "Casa", cat "Eletrodomésticos");
     ar-condicionado, ventilador, climatizador (nicho "Casa", cat "Ar e ventilação"; todo dia de dez a mar, pedido do Marcelo em 24/12);
     e no verão (dez a mar) piscina, cadeira de praia, cooler, guarda-sol (nicho "Casa", cat "Verão e piscina").
     volta às aulas (de dezembro a fevereiro, pedido do Marcelo em 25/12): mochila, lancheira, garrafa infantil, caderno, lápis de cor, tênis infantil, escrivaninha.
     Cats: "Bolsas e mochilas" (nicho "Calçados e roupas") e "Lancheiras e garrafas", "Material escolar", "Mesa de estudo" (nicho "Casa"). Tudo dessas cats entra
     sozinho em /volta-as-aulas/; tênis infantil ou de escola precisa do campo `"aulas": true`; mochila que não serve para escola, `"aulas": false`.
     Dê preferência a itens de R$ 100 a R$ 300 com ganhos extras, sem deixar a página sem opção barata.
     O card mostra "GANHOS EXTRAS NN%" (comissão total; viu 9% a 37%). Mesmas regras de nota/vendidos; prefira marca conhecida.
     Metade ou mais das novas do dia deve vir daqui. `origem` = "ganhos extras" (ou "ganhos extras: verão").
     Eletrodoméstico grande (geladeira, fogão, lava e seca) vale mesmo sem ganhos extras quando for marca forte (Consul, Brastemp, Electrolux, Samsung, LG) com desconto real.
   - Marcas conhecidas com grande desconto (pedido do Marcelo em 18/12): busque só em lojas oficiais (`_Loja_all`), que evita réplica e "preço de" inflado:
     - Nike: https://lista.mercadolivre.com.br/nike_Loja_all_Discount_50-100_NoIndex_True (nicho "Calçados e roupas"; bola e acessório de esporte vão em "Esporte e ciclismo")
     - Principia: https://lista.mercadolivre.com.br/principia_Discount_25-100_NoIndex_True (nicho "Beleza"; só vendedor PRINCIPIA ou "PRINCIPIA por ...")
     - Brinquedos de marca: https://lista.mercadolivre.com.br/lego_Loja_all_Discount_30-100_NoIndex_True e o mesmo com `mattel`, `hasbro`, `hot-wheels` no lugar de `lego` (nicho "Bebês e brinquedos", `cat` "Brinquedos", comissão 12%)
     - Outras marcas fortes, quando aparecerem: adidas, puma, olympikus, mizuno, asics, la-roche-posay, cerave, wella, philips, electrolux, oster (mesmo formato `<marca>_Loja_all_Discount_40-100_NoIndex_True`)
     Regra: vendedor tem que ser a marca (`.poly-component__seller` com o nome da marca), nota 4,5+ e 100+ vendidos.
     Filtro de 60% OFF ou mais só vale com loja oficial: fora dela aparece muito produto sem marca, com 1 avaliação e "preço de" inventado (ex.: cafeteira KoogMoon de "R$ 699" por R$ 209, testada em 18/12). Esses não entram.
     Faça 1 a 2 por dia desta lista, `origem` = "marca: <Marca>". Se o Gerador de links disser "não cumpre com os requisitos do Programa", descarte o produto.
   - Prioridades: leia `PRIORIDADES.md` (feito pelo relatório de domingo) e busque primeiro esses termos.
   - Tendências: abra https://tendencias.mercadolivre.com.br/ (e a página da categoria de cada nicho lá) e anote os termos em alta que combinam com os nichos.
     Para cada termo que combinar, busque também https://lista.mercadolivre.com.br/<termo-com-hifens>_Discount_10-100_NoIndex_True.
     Só use tendência com ligação real ao nicho; ignore o resto.
   - Concorrentes (WebFetch, sem login): https://www.promobit.com.br/cupons/loja/mercado-livre/ e https://www.pelando.com.br/cupons-de-descontos/mercado-livre (se abrir).
     Anote produtos dos nossos nichos que eles destacam e procure o mesmo anúncio (ou equivalente) no ML. Nunca copie texto deles.
   Dica: em 18/12/2026 o fetch() da busca voltou sem cards (a lista agora é montada no navegador). Navegue até cada URL na aba, espere uns 3 s e leia os `.poly-card` da própria página. Cupom fica em `.poly-price__discount-complement`
   ("com Cupom" = preço já com cupom; "R$ X OFF com Cupom" = cupom à parte). Nota em `.poly-component__review-compacted`.
   Filtre cards `.poly-card` que tenham "com Cupom" (prioridade) ou desconto de 25% ou mais.
   Ignore anúncios patrocinados ("Patrocinado", ou link do card que começa com `click1.mercadolivre`), produtos já em `ofertas.json` (compare título e foto) e itens sem avaliação.
Ofertas da Shopee (`loja` "Shopee", id `sp...`) entram e saem sozinhas pelo `shopee.py` (shopee.yml): não busque nem mexa nelas aqui; conte só as do Mercado Livre na meta de 4 a 6.
3. Reconfira as ofertas que já estão em `ofertas.json` (a conferência diária do GitHub não enxerga cupom, porque não está logada):
   para cada uma que aparecer nos resultados, atualize `preco`, `antigo` e `cupom` com o que o card mostra logado.
   Se não aparecer, abra a página do produto logado e confira; se o cupom acabou, `cupom` = "" e `preco` = preço atual.
4. Escolha de 4 a 6 no total (cerca de 2 por nicho), variando categoria (nota 4,5 ou mais), seguindo a prioridade do topo. Evite produtos de personagens/licenciados (LEGO de carro de marca real tudo bem; Star Wars, Disney etc. não). Gere os links em bloco no Gerador de links (uma URL de produto por linha; a saída mantém a ordem).
5. Para cada um, acrescente em `produtos` no `ofertas.json`, no mesmo formato dos existentes:
   `id` (ml + próximo número livre), `slug`, `link` (meli.la), `titulo` (curto, em português),
   `preco` (preço com desconto), `antigo` (preço riscado), `preco_ref` (= preco), `cat` (uma de `cfg.cats`),
   `img` (URL da foto do card, mlstatic), `desc` (1 frase), `pros` (2-3 linhas separadas por \n; em `desc` e `pros` não escreva preço nem porcentagem: o card já mostra, e o texto envelhece),
   `contras` ("Preço com cupom: ative o cupom na página do anúncio antes de comprar." se tiver cupom, senão ""),
   `cupom` ("ative no anúncio" se tiver cupom, senão ""), `dest` false, `data` (dd/mm/aaaa de hoje),
   `criado` (timestamp ms), `ativo` true, `nicho` ("Esporte e ciclismo", "Calçados e roupas", "Beleza", "Casa" ou "Bebês e brinquedos"), `loja` "Mercado Livre",
   `frete` true se o card diz frete grátis, `url_ml` (URL do anúncio), `origem` ("tendência: <termo>", "concorrente: <site>", "marca: <Marca>", "ganhos extras" ou "busca").
   Acessórios de bike (subseção /esporte-e-ciclismo/acessorios/): use as `cat` "Bombas e compressores", "Faróis de bike", "Lanternas traseiras", "Acessórios para bike" ou "Capacetes e proteção".
   Se o cupom é "R$ X OFF" à parte, `contras` = "Cupom de desconto à parte: ative no anúncio antes de comprar (pode ter valor mínimo)."
6. Apague de `produtos` os que estão com `"ativo": false` há mais de 60 dias (campo `data`). Até lá a página da oferta fica no ar como "Oferta encerrada" (bom para o Google).
7. Rode `python3 gerar_vale.py` e `python3 gerar_site.py` para conferir que não quebrou (não commite `vale/` nem `site/`).
8. `git pull --rebase` e depois commit + push em `main` com a mensagem "Ofertas novas dd/mm".
   Antes, acrescente em `cfg.cats` as categorias novas de Beleza se precisar (ex.: "Cabelo", "Pele", "Maquiagem", "Perfumes").
9. Termine com um resumo curto: quantas entraram (título, preço e origem), as tendências usadas e quantas saíram.

## Amazon (loja "Amazon", tag valeocupom-20)
**PAUSADA desde 27/12/2026 (decisão do Marcelo): produto da Amazon só entra com foto. Pule esta seção até existir `cfg.amazon_api`.**
Os 5 primeiros (az1 a az5) estão em `ofertas.json` com `ativo` false: com a API, preencha `preco` e `img` por ela e volte `ativo` para true.
Enquanto isso, a Amazon aparece pelo `amazon.json`: só produto com vídeo oficial da marca E com selo no prazo. O selo ("Menor preço que achamos hoje")
só vale quando o Marcelo disse o preço da Amazon no dia e ele era o menor para o MESMO modelo: `selo_ate` = hora em que ele disse + 24 h. Passou disso, o card some sozinho.
Nunca escrever o preço da Amazon no site, nem comparar com o Mercado Livre na tela (termos do ML, 5.3; políticas do Associados). Não mexa nele na busca diária.
Ofertas do ML com vídeo ficam no `videos.json` (preço e link vêm de `ofertas.json`).
O texto abaixo é de antes da pausa.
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

## Topo da página inicial (pedido do Marcelo em 28/12/2026)
Ordem: "O cupom tá na nota", "Verão na Amazon" (só com selo no prazo), "Recordistas de desconto" (4 maiores fora do verão), "Verão com preço campeão" (4 maiores descontos de verão) e depois o que já existia.
As duas faixas saem sozinhas dos dados de `ofertas.json`: não há lista à mão. Quando as 3 vendas da Amazon saírem, ela volta para depois do "Até R$ 70" (função `lista`, no `gerar_vale.py`).
No `amazon.json`, "igual_a" é o id da oferta do Mercado Livre com o mesmo produto: ela sai da faixa de vídeos da home enquanto o selo da Amazon valer.
