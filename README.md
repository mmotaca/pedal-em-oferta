# Pedal em Oferta

- `ofertas.json`: as ofertas (mesmo formato do backup do painel). Trocar este arquivo atualiza o robô e o site.
- `postar.py`: posta 1 oferta por vez no canal do Telegram (cupom e maior desconto primeiro).
- `.github/workflows/postar.yml`: horários (8h, 12h, 18h e 21h de Brasília). Botão "Run workflow" posta na hora.
- `estado.json`: o que já foi postado no ciclo atual (o robô atualiza sozinho).
- `gerar_site.py` + `.github/workflows/site.yml`: site vitrine no GitHub Pages (https://mmotaca.github.io/pedal-em-oferta/), refeito a cada mudança no ofertas.json.

Configuração no GitHub (Settings > Secrets and variables > Actions):
- Secret `TELEGRAM_TOKEN`: token do robô (BotFather).
- Variable `TELEGRAM_CANAL`: @usuario_do_canal.
- Variable `SITE_URL`: endereço do site (opcional, cria o botão "Todas as ofertas").

Shopee (comissão extra):
- `shopee.py` + `.github/workflows/shopee.yml` (6h52 e 15h52 de Brasília): confere as ofertas da Shopee pela API oficial de afiliados
  (sai se acabou o período da comissão extra, a comissão extra zerou, o preço subiu mais de 30% ou o desconto acabou)
  e completa até `cfg.shopee.meta` (padrão 12) com itens novos de comissão extra, nota 4,6+, 15%+ de desconto e 100+ vendas.
- Ajustes opcionais em `ofertas.json` > `cfg.shopee` (meta, novas_por_dia, nota_min, desconto_min, vendas_min, comissao_extra_min, termos por nicho).
- Secrets `SHOPEE_APP_ID` e `SHOPEE_SECRET`: gerados em https://affiliate.shopee.com.br/open_api. Sem eles, o robô só avisa e não mexe em nada.
- Teste rápido: `SHOPEE_APP_ID=... SHOPEE_SECRET=... python3 shopee.py --teste "tenis"`.

## Cuidado ao juntar PR com commits dos robôs

Os robôs gravam commits com "[skip ci]" no branch. No squash, o GitHub copia essas mensagens para o commit da main, e aí o Cloudflare não publica o site. Ao juntar, escreva a mensagem do commit à mão, sem esse texto.

## Guias com conta (série diária)

- Um arquivo em `guias/*.json` por guia. `gerar_vale.py` publica em `/guia/<slug>/`, lista no alto de `/guia/` e põe o link nas ofertas das categorias de `cats`.
- Na calculadora, cada aparelho usa `kwh_h` (por hora), `kwh_ano` (etiqueta de ar-condicionado, 2.080 h) ou `kwh_mes` (sempre ligado, como geladeira). `max_w` é opcional.
- Fotos do carrossel: o push do JSON num branch `claude/**` roda "Fotos do guia", que salva em `guias/fotos/`. Depois, `node guias/carrossel.js guias/<guia>.json <pasta>` monta TikTok, Instagram e a imagem de compartilhar.
- Postar no Instagram, depois do ok: copie as fotos para `guias/instagram/<guia>/`, junte na main e rode "Guia no Instagram" (`guia-instagram.yml`) com o nome do JSON.
- `calc.tipo: "peso"` troca a calculadora de luz pela de peso da mochila; `recibo.un` e `un` no slide de barras trocam o R$ por outra unidade; `carrossel.capa` escolhe as fotos da capa quando `fotos` tem mais de duas.
