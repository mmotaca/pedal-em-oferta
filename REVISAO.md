# Revisão diária de preço e cupom (roda todo dia, 19h de Brasília)

Objetivo: conferir, logado no Mercado Livre, o preço e o cupom de TODAS as ofertas ativas de `ofertas.json`.
A conferência das 6h37 no GitHub não vê cupom (não está logada). Esta revisão corrige isso.
Não busca ofertas novas (isso é o BUSCA.md, todo dia às 20h).

## Regras
- Só use o Chrome do Marcelo (ferramentas Claude in Chrome). Ele já está logado no Mercado Livre lá.
  Se o Chrome não responder ou o ML não estiver logado, pare sem mudar nada e avise em uma frase.
- Nunca compre, nunca adicione ao carrinho, nunca mude configuração da conta, nunca poste no Telegram, nunca digite senha.
- Não troque o `link` (meli.la) de nenhuma oferta.

## Amazon (loja "Amazon")
- Não grave preço nem foto das ofertas da Amazon (`preco` e `img` ficam vazios até a API liberar; regra do Associados).
- Só abra a página do produto (o `link`, que já tem `?tag=valeocupom-20`) e confira se está disponível e ainda com nota 4,3+.
  Indisponível, "não disponível no momento" ou nota abaixo de 4,3: `ativo` = false. Nunca troque a tag do link.

## Passos
1. Clone `mmotaca/pedal-em-oferta` (add_repo, acesso push) e leia `ofertas.json`.
2. No Chrome, numa aba nova, para cada produto com `"ativo": true` e `loja` "Mercado Livre" (pule os de `loja` "Shopee": o `shopee.py` confere esses sozinho pela API):
   - Jeito que funciona: navegue para o `link` (meli.la) sozinho numa chamada, e na chamada seguinte leia
     `.rl-card-featured-wrapper` (espere ~2 s). O card logado já mostra preço riscado, preço atual e cupom.
     "XX% OFF com Cupom" ou "com Cupom" logo após o preço = o preço mostrado JÁ é com cupom.
     "R$ 20 OFF com Cupom" ou "com Cupom por seguir a loja" = cupom à parte (o preço mostrado é sem ele; conta como cupom).
   - Ache a página do produto: o card em destaque do `link` (meli.la)
     e pegue a URL do anúncio (produto.mercadolivre.com.br/... ou www.mercadolivre.com.br/.../p/...).
     Guarde essa URL no campo `url_ml` do produto para as próximas revisões irem direto nela.
   - Na página do anúncio, logado, leia: preço atual, preço riscado, se há cupom ("Cupom", "Aplicar cupom")
     e o preço com cupom quando aparecer, e se o anúncio está pausado/esgotado.
3. Atualize cada produto:
   - Anúncio encerrado, pausado ou sem estoque: `ativo` = false (não apague; o BUSCA.md apaga depois de 60 dias).
   - Tem cupom: `cupom` = "ative no anúncio", `preco` = preço com cupom (se a página mostrar; senão o preço atual),
     `contras` = "Preço com cupom: ative o cupom na página do anúncio antes de comprar."
   - Cupom acabou: `cupom` = "", `contras` = "" (ou só a parte do Pix), `preco` = preço atual.
   - `antigo` = preço riscado. Sem preço riscado e sem cupom: deixou de ser oferta, `ativo` = false.
   - `preco_sem_cupom` = preço atual sem cupom. `preco_ref` = `preco`.
   - Se o preço final subiu 30% ou mais em relação ao `preco_ref` anterior e o desconto ficou abaixo de 10%, `ativo` = false (deixou de ser oferta).
   - Quando algo mudou, `data` = hoje (dd/mm/aaaa).
   - Oferta com `preco_plano` true (Galaxy S26): o card do meli.la mostra o preço do plano de troca. Leia o preço da compra normal na página do produto (`url_ml`).
   - Comece pelas ofertas com o campo `conferir`: a conferência sem login achou outro preço nelas. Depois de conferir, apague o campo.
   - As ofertas de `videos.json` abrem a página inicial: confira essas primeiro. Se o preço é no Pix, `contras` começa com "Preço no Pix." e traz o valor parcelado de hoje.
     Não edite `videos.json` nem `amazon.json` na revisão: oferta inativa some da vitrine sozinha, e o selo da Amazon vence sozinho.
4. Se o preço mudou, rode `acertar_textos(p)` do `verificar.py` em cada oferta alterada: ele deixa a porcentagem e o "por menos de R$"
   de `desc`, `pros` e `contras` iguais ao preço novo. Fora isso, não mexa em `dest`, `titulo`, `desc`, `pros`, `img`, `slug`, `id`, `nicho`, `loja`.
5. Rode `python3 gerar_vale.py` para conferir que não quebrou (não commite a pasta `vale/`).
6. Sempre grave `cfg.ultima_revisao` = hoje (aaaa-mm-dd) em `ofertas.json`, mesmo sem outras mudanças (o vigia das 21h30 confere isso).
   Depois `git pull --rebase`, commit e push em `main` com a mensagem "Revisão de preços dd/mm".
7. Viagens (`viagens.json`, pacotes da Decolar). Faça por último, no mesmo commit ou em outro; se a Decolar não abrir, pule e avise.
   - Para cada pacote com `"ativo": true`, abra `https://www.decolar.com` + `caminho` direto (não pelo link da Awin, para não gerar clique falso).
     A página leva de 10 a 20 s e já vem com voo e hotel escolhidos. Se pedir verificação que não passa sozinha, pare: não tente contornar.
   - Regrave o que a página mostrar: `preco` e `antigo` (por pessoa; sem preço riscado, `antigo` = null), `hotel`, `nota`, `onde`, `cafe`, `parcelas` (sem juros), `voo`
     (aeroportos e horários) e `conferido` = hoje (aaaa-mm-dd). Nunca regrave `conferido` sem ter aberto o pacote.
   - Não abriu, sem vaga, ou ida a menos de 10 dias: troque as datas (em `ida`, `volta`, `noites` e `caminho`) por outras próximas que abram com
     hotel nota 8 ou mais, ou marque `ativo` = false. Prefira voo direto e o menor preço.
   - Links `/trip/bundle/` da Decolar dão erro e o preço da lista de pacotes nem sempre bate: vale só o preço da página do pacote aberto.
   - Preço com mais de 2 dias sem conferência some sozinho do site.
   - eSIM da Simbye (`esim.json`), no máximo uma vez por semana: numa aba em `https://simbye.com/pt`, `fetch(caminho + '.js')` de cada destino traz os planos
     (`price` em centavos, moeda em `Shopify.currency.active`, que tem de ser USD). Regrave `gb1` (1 GB, 7 dias), `gb5` (5 GB, 30 dias) e `conferido`.
     Não use o link da Awin para conferir. Preço com mais de 7 dias sem conferência some sozinho do card.
8. Termine com um resumo curto: quantas conferidas, quantas mudaram de preço (título: antes → depois), cupons que acabaram ou apareceram, e quantas saíram.
