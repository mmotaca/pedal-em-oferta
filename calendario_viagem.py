"""Calendário da página "Viagem - Vale o Cupom": 30 posts sem preço (dicas e perguntas), lidos por facebook.py.

Mesmo formato do calendario_bike.py. Cada semana: (tema, [], posts). Cada post: (título, itens da arte, texto, link no fim do texto ou "").
Sai um por dia de post (dia sim, dia não). O de feriados e o de Carnaval ficam no começo por causa das datas de 2027.
Fontes das regras: power bank, Agência Gov 20/05/2026; RG no Mercosul, JB 05/12/2026; menores, JB 21/12/2026.
"""

PACOTES, ESIM = "https://valeocupom.com.br/viagens/", "https://valeocupom.com.br/viagens/esim/"

SEMANAS = [
    ("Planejar 2027", [], [
        ("Para onde você vai em 2027?", ["Praia no Nordeste", "Serra e friozinho", "Cidade grande", "Fora do Brasil", "Casa da família"],
         "Conta aqui nos comentários. A gente procura pacotes para os destinos que mais aparecerem.", ""),
        ("Feriados para viajar em 2027", ["26/3, sexta: Paixão", "27/5, quinta: Corpus Christi", "7/9, terça", "12/10, terça", "2/11, terça", "15/11, segunda"],
         "Salve esta lista. Nos de terça e no de quinta, um dia de folga já rende 4 dias de viagem. Corpus Christi não é feriado em toda cidade, então confira na sua.\n\nQual deles você já vai marcar?", PACOTES),
        ("Carnaval é dia 9 de fevereiro", ["Compare voo + hotel junto", "Olhe as cidades vizinhas", "Tente ir na sexta cedo", "Ou voltar na quinta"],
         "É a época em que o preço mais sobe. Se a data é fixa, mexa no resto: aeroporto, horário e cidade ao lado.\n\nVocê viaja ou descansa em casa?", PACOTES),
        ("Data flexível ajuda no preço", ["Teste terça e quarta", "Mude a ida em 1 dia", "Compare a semana toda", "Fuja de véspera de feriado"],
         "O mesmo voo e o mesmo hotel mudam de preço de um dia para o outro. Antes de fechar, teste pelo menos três datas.", PACOTES),
        ("O preço final tem tudo isto?", ["Taxa de embarque", "Mala despachada", "Marcação de assento", "Café da manhã", "Traslado do aeroporto"],
         "A oferta mais barata da tela nem sempre é a mais barata no fim. Vá até a última página, antes de pagar, e só então compare.", ""),
        ("Praia ou montanha?", ["Praia", "Montanha", "Os dois", "Hotel com piscina"],
         "Só vale uma resposta. Comenta aqui embaixo.", ""),
        ("Quanto levar de dinheiro?", ["Comida por dia", "Transporte por dia", "Passeios", "Lembrancinhas", "Reserva para imprevisto"],
         "Some os quatro primeiros pelo número de dias e guarde a reserva à parte. Fazer essa conta antes evita a fatura surpresa depois.", ""),
    ]),
    ("Hotel sem arrependimento", [], [
        ("Antes de reservar o hotel", ["Veja no mapa", "Leia as notas mais baixas", "Confira o ar-condicionado", "Olhe o cancelamento", "Veja se tem café"],
         "As avaliações ruins contam o que a foto não mostra. Se três pessoas reclamam da mesma coisa, acredite.", PACOTES),
        ("Hotel longe pode sair caro", ["Some o transporte do dia", "Veja a rua à noite", "Meça a distância a pé", "Conte o tempo no trânsito"],
         "Diária barata longe de tudo vira gasto com carro de aplicativo. Faça a soma antes de escolher.", ""),
        ("O que mais pesa na escolha?", ["Preço", "Localização", "Café da manhã", "Piscina", "Nota dos hóspedes"],
         "Na hora de escolher hotel, o que vem primeiro para você?", ""),
        ("Viajando com criança", ["Berço ou cama extra", "Até que idade não paga", "Piscina infantil", "Mercado por perto", "Quarto longe do barulho"],
         "Pergunte ao hotel antes de reservar. A idade de gratuidade muda de um para o outro.", ""),
        ("Voo + hotel ou separado?", ["Monte o pacote", "Procure o voo sozinho", "Procure o hotel sozinho", "Compare o total com taxas"],
         "Às vezes o pacote ganha, às vezes não. São cinco minutos de conta, com as mesmas datas e o mesmo hotel.", PACOTES),
        ("Sua melhor viagem", ["Para onde foi?", "Com quem?", "O que mais marcou?"],
         "Conta aqui embaixo. Se tiver foto, posta nos comentários.", ""),
        ("Pediram Pix fora do site?", ["Pare", "Não clique no link", "Ligue para o hotel", "Pague só no canal oficial"],
         "Golpista se passa por hotel e manda mensagem pedindo pagamento por fora. Na dúvida, procure você mesmo o telefone oficial e confirme.\n\nMande para quem está com viagem marcada.", ""),
    ]),
    ("Mala e documentos", [], [
        ("Mala de praia para 5 dias", ["2 roupas de banho", "5 camisetas", "2 shorts", "1 roupa para a noite", "Chinelo e 1 tênis", "Protetor e boné"],
         "Dá para levar tudo em uma mala de mão. Confira na sua passagem o peso e o tamanho que a companhia aceita.", ""),
        ("Power bank no avião", ["Só na bagagem de mão", "No máximo 2 por pessoa", "Até 100 Wh cada um", "Nunca na mala despachada", "Guarde embaixo do banco"],
         "As regras ficaram mais duras em 2026. Um power bank de 100 Wh tem cerca de 27.000 mAh. Durante o voo, não ligue o carregador no USB do avião.\n\nSalve para não perder o seu no embarque.", ""),
        ("O que não pode ficar em casa", ["Documento com foto", "Cartão e um pouco de dinheiro", "Remédio de uso contínuo", "Carregador", "Reserva salva no celular"],
         "Deixe tudo isso na bagagem de mão. Se a mala atrasar, você continua a viagem.", ""),
        ("Argentina só com RG?", ["Sim, a turismo", "Uruguai e Paraguai também", "CNH não serve", "RG em bom estado", "Foto que pareça com você"],
         "Para esses três países, o RG basta no turismo. Prefira um emitido há menos de 10 anos: companhias podem recusar documento antigo. Na dúvida, leve o passaporte.", ESIM),
        ("Filho viajando sem os pais", ["Menor de 16: autorização", "16 e 17: pode, com documento", "Exterior com 1 dos pais:", "autorização do outro"],
         "No Brasil, menor de 16 anos sem os pais costuma precisar de autorização. Para o exterior, menor de 18 que vai com só um dos pais precisa da autorização do outro, com firma reconhecida. Há exceções, então confira com a companhia e o cartório bem antes.", ""),
        ("Mala que não some", ["Tire foto dela fechada", "Ponha nome e telefone", "Prenda uma fita colorida", "Tire etiquetas antigas", "Guarde o comprovante"],
         "Mala preta tem aos montes na esteira. A foto ajuda muito se você precisar registrar uma perda.", ""),
        ("O que você sempre esquece?", ["Carregador", "Escova de dentes", "Protetor solar", "Pijama", "Remédio"],
         "Confessa aqui nos comentários.", ""),
    ]),
    ("No destino e no exterior", [], [
        ("Internet fora do Brasil", ["Roaming da operadora", "Chip comprado lá", "eSIM comprado antes", "Só Wi-Fi do hotel"],
         "Com o eSIM você compra antes, instala em casa e liga quando pousar, sem tirar o chip do Brasil. Veja se o seu celular aceita: digite *#06# e procure o número EID.", ESIM),
        ("Celular pronto para viajar", ["Baixe o mapa da cidade", "Salve reservas em PDF", "Anote o endereço do hotel", "Baixe o tradutor", "Ative a busca do aparelho"],
         "Faça tudo no Wi-Fi de casa. Se a internet falhar no desembarque, você já tem o que precisa.", ESIM),
        ("Primeira vez de avião?", ["Chegue com antecedência", "Faça o check-in pelo celular", "Tenha o documento na mão", "Confira o portão no painel", "Mascar chiclete ajuda"],
         "O chiclete é para o ouvido, na subida e na descida. Já voou? Deixa uma dica para quem vai pela primeira vez.", ""),
        ("Passeio: feche com calma", ["Pergunte o que está incluso", "Compare duas agências", "Leia avaliações recentes", "Peça recibo", "Veja se depende da maré"],
         "Em cidade de praia, muito passeio só vale a pena na maré baixa. Olhe a tábua de marés antes de escolher o dia.", ""),
        ("Comer bem gastando menos", ["Ande 3 quadras da orla", "Almoce no quilo", "Pergunte a quem mora lá", "Compre água no mercado"],
         "Na beira da praia o preço é outro. Qual foi a melhor comida que você já provou viajando?", ""),
        ("Viajar com quem?", ["Família", "Amigos", "Casal", "Sozinho"],
         "Com quem é a sua próxima viagem?", PACOTES),
        ("Alugar carro sem susto", ["Fotografe o carro todo", "Entenda a franquia", "Devolva com o mesmo tanque", "Veja quem pode dirigir", "Pergunte do pedágio"],
         "As fotos na retirada, com data, evitam discussão na devolução.", ""),
        ("Qual cidade falta na sua lista?", ["Maceió", "Natal", "Porto Seguro", "Recife", "João Pessoa"],
         "São cinco das mais buscadas para o verão. Qual você ainda não conhece?", PACOTES),
        ("Casa fechada na viagem", ["Feche o registro de água", "Tire aparelhos da tomada", "Leve o lixo para fora", "Peça a alguém para olhar", "Poste as fotos na volta"],
         "Salve e confira na véspera. Viajar tranquilo começa por aqui.", ""),
    ]),
]

POSTS = [{"semana": s, "cats": cats, "titulo": t, "itens": itens, "texto": texto, "link": link}
         for s, cats, posts in SEMANAS for t, itens, texto, link in posts]
