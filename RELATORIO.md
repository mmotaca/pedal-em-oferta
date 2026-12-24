# Relatório semanal (todo domingo, 22h de Brasília)

Objetivo: mostrar ao Marcelo como foi a semana, comparar com os concorrentes, apontar tendências
e deixar as prioridades da próxima busca prontas em `PRIORIDADES.md`.
Escreva em português simples, frases curtas, sem jargão. Nunca invente número: se não conseguiu ler uma fonte, diga "não consegui ler X".

## Regras
- Só leitura em todos os painéis. Nunca mude configuração, nunca poste, nunca compre, nunca digite senha.
- Navegadores: use o Chrome do Marcelo (Claude in Chrome) para Mercado Livre, Google Search Console e Bing.
  Para o Cloudflare use o navegador do app (ferramentas Claude_Browser) se estiver disponível; senão tente no Chrome.
  Se um painel pedir login, pule essa parte e avise.

## Passos
1. Clone `mmotaca/pedal-em-oferta` (add_repo, acesso push) e leia `ofertas.json` e `estado.json`.
2. Números da semana (últimos 7 dias):
   - Site: Cloudflare > Web Analytics > valeocupom.com.br: visitas, páginas vistas, páginas mais vistas, de onde vieram (referências).
   - Google: Search Console (sc-domain:valeocupom.com.br) > Desempenho: cliques, impressões, posição média, 10 principais buscas e páginas. Em Páginas/Indexação: quantas indexadas e erros.
   - Bing Webmaster (valeocupom.com.br): cliques e impressões. Abra também o relatório "AI Performance" e anote quantas vezes o Copilot/Bing IA citou o site e em quais páginas (se ainda não houver dados, diga isso).
   - Mercado Livre Afiliados (https://www.mercadolivre.com.br/afiliados/hub e relatórios): cliques, vendas e comissão da semana.
   - Telegram: número de inscritos em https://t.me/s/valeocupom (WebFetch).
   - Instagram @valeocupom: seguidores (se o navegador do app estiver logado no Instagram).
   - Ofertas: quantas ativas por nicho, quantas entraram e saíram na semana (git log de ofertas.json).
3. Concorrentes (WebFetch, sem login, nunca copie texto):
   - https://www.promobit.com.br/cupons/loja/mercado-livre/
   - https://www.pelando.com.br/cupons-de-descontos/mercado-livre
   - https://www.cupomonline.com.br/ (página de Mercado Livre mais recente)
   Anote: cupons gerais do ML que eles mostram (valor, mínimo), produtos dos NOSSOS nichos que eles destacam,
   e o formato dos títulos. Compare com `ofertas.json`: o que eles têm e nós não.
4. Tendências:
   - https://tendencias.mercadolivre.com.br/ (geral e categorias dos nossos nichos)
   - Google Trends Brasil, últimos 7 dias, para termos dos nichos (ex.: bicicleta, tênis de corrida, skincare).
   - Próximas datas do calendário (site /datas/) nos próximos 45 dias.
   Só conte o que tem ligação real com os nichos.
5. Escreva `PRIORIDADES.md` (substitui o anterior) com até 10 linhas: termo ou produto, nicho e motivo
   (ex.: "tênis de corrida feminino; Calçados e roupas; em alta no ML e destaque no Promobit").
   A busca diária (BUSCA.md) lê esse arquivo.
6. Salve o relatório em /mnt/project-files/afiliado/relatorios/relatorio-AAAA-MM-DD.md com as seções:
   Resumo (3 linhas), Números da semana (tabela com semana atual e anterior quando houver),
   Concorrentes (o que fazem e nós não), Tendências, O que muda na próxima semana,
   Suas tarefas (só o que o Marcelo precisa fazer: 2 ofertas prontas para postar no Pelando com título e link meli.la,
   e qualquer login que expirou. Canal de WhatsApp: fora do ar até o Marcelo ter um número novo).
7. `git pull --rebase`, commit e push de `PRIORIDADES.md` com a mensagem "Prioridades da semana dd/mm".
8. Responda com o resumo do relatório em até 10 linhas e o caminho do arquivo.

## Tema da semana no Facebook

Atualize `facebook.json` com o tema forte da próxima semana (`nome`, `cats` de ofertas.json e `ate`, no formato AAAA-MM-DD). O robô do Facebook tira 2 de cada 3 posts desse tema. Sem tema válido, ele posta de todos os nichos.
