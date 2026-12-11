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
