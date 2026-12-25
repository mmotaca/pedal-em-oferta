# Reels do dia (Instagram @valeocupom)

Regra do Marcelo (18/12/2026): um Reels por dia, mas **só depois que ele escolher o tema**.
Nada sai sem a resposta dele no dia.

## 1. Lembrete (tarefa agendada)

1. Leia `reels/historico.json` (categorias já usadas) e `ofertas.json` (só `ativo` diferente de `false`, com `img`).
2. Monte 3 sugestões de tema, cada uma com pelo menos 4 ofertas ativas:
   - **Recomendada:** categoria (`cat`) ou nicho diferente dos 2 últimos dias do histórico, priorizando ganhos extras, marca conhecida, cupom e desconto.
   - Varie entre os nichos: Esporte e ciclismo, Calçados e roupas, Beleza, Casa, Bebês e brinquedos.
   - Pode ser tema de ocasião, se fizer sentido na data (Natal, verão, volta às aulas): "presentes até R$ 100", "itens de verão".
3. Pergunte ao Marcelo num card de decisão: "Qual tema para o Reels de hoje?", 3 opções + recomendada. Uma linha de motivo.
4. Termine o turno e espere a resposta. Se ele não responder no dia, não poste.

## 2. Depois da resposta

1. Escolha 5 ofertas do tema (4 se não houver 5): preço baixo primeiro, desconto real, marca conhecida, cupom. Ordem: do mais barato ao mais caro.
2. Escreva a narração. **Naturalidade é o pedido principal dele:**
   - Fale como gente: frases curtas, tom de conversa, como quem conta uma dica para um amigo.
   - Nunca leia endereço de site, "ponto com", "bê érre" nem sigla. O final é só: "Os links estão na bio." (o site aparece escrito na tela).
   - Preço por extenso do jeito que se fala: "vinte e quatro e noventa e nove", "por menos de setenta reais". Sem "R$", sem "reais e centavos".
   - Nome curto do produto ("Creatina Soldiers de um quilo"), sem código, sem gramatura picada.
   - Abertura que chama atenção, até ~2 s: "Achei cinco suplementos até oitenta reais!"
   - Cada oferta cabe em ~3 s (até ~12 palavras). Varie o começo: "Essa aqui...", "E olha essa...", "Pra fechar...".
   - Não prometa nada que não está no anúncio (prazo, estoque, frete grátis).
3. Gere o áudio com ElevenLabs (Composio, `ELEVENLABS_TEXT_TO_SPEECH`), um arquivo por cena:
   - voz `TX3LPaxmHKxFdv7VOQHJ`, modelo `eleven_multilingual_v2`, `seed` 42,
   - `voice_settings`: `{"stability": 0.4, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": true}`.
   - Salve como `reels/narracao/<AAAA-MM-DD>/t0.mp3` (abertura), `t1..tN.mp3` (ofertas, na ordem de `ids`), `t{N+1}.mp3` (final).
   - Corte silêncio e acelere 1,12x antes de salvar (deixe mp3 128k):
     `ffmpeg -i in.mp3 -af "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo=1.12" -b:a 128k tN.mp3`
4. Escreva `reels/pedido.json`:
   ```json
   {"data": "AAAA-MM-DD", "categoria": "<cat ou tema>", "capa": ["5 suplementos", "até R$ 80"],
    "ids": ["ml50", "..."], "legenda": "<1ª linha da legenda, com 1 emoji>",
    "tags": "#tema #... #ofertas #achadinhos #mercadolivre", "postar": true}
   ```
   Capa: linha 1 curta (até ~14 letras), linha 2 com o preço máximo arredondado para cima ("até R$ 80") ou o maior desconto.
5. Faça commit dos mp3 e do pedido e envie (push) no seu branch `claude/...`. O workflow **Reels do dia** (`.github/workflows/reels.yml`)
   monta o vídeo no GitHub (lá as fotos do Mercado Livre baixam), confere os preços no Mercado Livre e posta como Reels, aparecendo também no feed.
   Se algum preço mudou, ele **não posta** e mostra o motivo no log.
6. Acompanhe o run (`gh api repos/mmotaca/pedal-em-oferta/actions/runs?branch=<seu branch>`). No fim, mande ao Marcelo o link do Reels
   (`reels/historico.json` ou log "Reels postado:"). Se falhou por preço, troque a oferta e envie um pedido novo com a mesma data.

Este container não acessa as fotos do Mercado Livre (http2.mlstatic.com). Não tente baixar por outro caminho: o vídeo é montado no GitHub.

## Vídeo de um produto só (Reels e TikTok)

`"tipo": "unico"` no `reels/pedido.json` usa `reels/unico.py`: movimento de câmera sobre a foto do anúncio, um texto por fala e final com o site e a busca.
Exemplo completo no pedido de 24/12/2026 (`2026-12-24-wide-leg`). Oferta da Shopee é conferida pela API de afiliados.
`python3 reels/unico.py` aceita uma foto local como 4º argumento, só para prévia.

### Cenas reais de banco livre (formato aprovado pelo Marcelo em 25/12/2026)

Em vez da foto, uma cena pode usar `"clipe": {"url": "https://videos.pexels.com/video-files/<id>/<arquivo>.mp4", "ini": 0}`.
Abra com 2 cenas reais que mostram o problema (até ~7 s) e depois entre com a foto do produto, o preço e o final. `"chamada"` troca o título da tela final.

- Só Pexels: a licença permite uso comercial e edição. Vídeo de anúncio, de loja ou de outra pessoa não entra sem autorização por escrito.
- Nada de rosto identificável nem marca visível na cena. Assista ao trecho antes.
- A cena mostra a situação, nunca outro produto passando pelo anunciado. O selo "Cena ilustrativa" entra sozinho.

```json
{"linhas": ["Você enxergaria", "esse ciclista?"], "sub": "estrada escura, sem luz",
 "clipe": {"url": "https://videos.pexels.com/video-files/41455235/17774180_1080_1920_60fps.mp4", "ini": 0}}
```
