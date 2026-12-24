"""Calendário da página "Bike - Vale o Cupom": 30 posts sem produto (dicas e perguntas), um por dia, lidos por facebook.py.

Cada semana: (tema, categorias de oferta que combinam, posts). Cada post: (título, itens da arte, texto, link do comentário ou "").
"""

S = "https://valeocupom.com.br/guia/"
FAROIS, LANT, BOMBAS, PECAS, BIKES, ACESS = (S + x + "/" for x in (
    "farois-de-bike", "lanternas-traseiras", "bombas-e-compressores", "pecas-e-componentes", "bicicletas", "acessorios-para-bike"))

SEMANAS = [
    ("Segurança e luz", ["Faróis de bike", "Lanternas traseiras", "Capacetes e proteção"], [
        ("Check de 1 minuto antes de sair", ["Pneus cheios", "Freios pegando bem", "Corrente limpa", "Rodas bem presas", "Luzes carregadas"],
         "Um minuto agora evita voltar empurrando a bike. Salve este check e faça antes de cada pedal.\n\nQual desses você sempre esquece?", ""),
        ("Onde você mais pedala?", ["Rua", "Ciclovia", "Trilha", "Estrada", "Rolo em casa"],
         "Queremos postar ofertas e dicas que servem pra você. Conta aqui nos comentários onde você mais pedala.", ""),
        ("Pedal à noite: apareça", ["Luz branca na frente", "Luz vermelha atrás", "Roupa clara ou refletiva", "Bateria carregada"],
         "À noite, ser visto importa tanto quanto enxergar. Farol na frente, lanterna atrás e algo refletivo no corpo já mudam muito.", FAROIS),
        ("Capacete no lugar certo", ["Reto na cabeça", "2 dedos acima da sobrancelha", "Tiras em V sob a orelha", "1 dedo de folga no queixo", "Não pode balançar"],
         "Capacete torto ou frouxo protege menos. Ajuste na frente do espelho e, depois de uma queda forte, troque, mesmo que não veja trinca.", ""),
        ("O que a lei pede na bike", ["Campainha", "Sinalização na frente", "Sinalização atrás", "Refletor lateral e no pedal", "Espelho do lado esquerdo"],
         "É o que o artigo 105 do Código de Trânsito lista para a bicicleta. O capacete não está nessa lista, mas a gente recomenda usar sempre.\n\nSua bike tem tudo?", LANT),
        ("Carro passando? 1,5 metro", ["É a distância lateral mínima", "Está no CTB, artigo 201", "Vale para todo motorista"],
         "O motorista tem que guardar 1,5 metro de distância lateral ao passar por um ciclista. Marque aquele amigo que dirige e ainda não sabe disso.", ""),
        ("Qual o maior perigo na rua?", ["Buraco", "Porta de carro", "Ônibus colado", "Cachorro solto", "Celular ao volante"],
         "Qual desses mais te assusta no pedal? Conta aqui, e se tiver um truque pra se proteger, ensina pra turma.", ""),
    ]),
    ("Manutenção em casa", ["Bombas e compressores", "Peças e componentes", "Ferramentas e manutenção"], [
        ("Quanto de ar vai no pneu?", ["Veja a faixa na lateral", "Mais peso, mais pressão", "Trilha: perto do mínimo", "Asfalto: perto do máximo", "Confira toda semana"],
         "Todo pneu traz a pressão mínima e a máxima escritas na lateral. Fique sempre dentro dessa faixa: pneu murcho pesa no pedal e fura mais fácil.", BOMBAS),
        ("Corrente limpa em 5 passos", ["Passe desengraxante", "Esfregue com escova", "Seque com pano", "1 gota de óleo por elo", "Tire o excesso"],
         "Óleo em excesso junta areia e gasta a corrente. Por isso o último passo é o mais importante: passe um pano seco no final.", ""),
        ("Furou? Troque a câmara", ["Tire a roda", "Solte um lado do pneu", "Ache o que furou", "Ponha a câmara com pouco ar", "Encaixe e encha"],
         "Não pule o passo 3. Se o espinho ou o caco continuar no pneu, a câmara nova fura na hora. Passe os dedos por dentro com cuidado.\n\nSalve para quando precisar.", BOMBAS),
        ("Hora de trocar o freio?", ["Barulho de metal", "Alavanca no guidão", "Freia menos que antes", "Sapata lisa, sem ranhura"],
         "Se apareceu qualquer um desses sinais, olhe as pastilhas ou as sapatas antes do próximo pedal. Freio é a última coisa pra deixar pra depois.", PECAS),
        ("Kit que cabe no selim", ["Câmara reserva", "2 espátulas", "Bomba pequena", "Chaves allen", "Remendo"],
         "Com esses 5 itens você resolve a maioria dos problemas na rua. O que mais você leva na sua bolsinha?", BOMBAS),
        ("Já ficou a pé no pedal?", ["Pneu furado", "Corrente partida", "Câmbio torto", "Bateu a fome", "Choveu"],
         "Todo mundo que pedala tem uma história dessas. Conta a sua: o que aconteceu e como você voltou pra casa?", ""),
        ("Que barulho é esse?", ["Rangido: corrente seca", "Chiado: freio sujo", "Clique: pedal ou pedivela", "Estalo no selim: canote"],
         "São as causas mais comuns, e vale começar por elas. Se o barulho continuar depois de limpar e apertar, leve a um mecânico.", PECAS),
    ]),
    ("Escolher a bike certa", ["Bicicletas"], [
        ("Qual o tamanho da sua MTB?", ["1,50 a 1,60 m: quadro 15", "1,60 a 1,70 m: quadro 16 ou 17", "1,70 a 1,80 m: quadro 17 ou 18", "1,80 a 1,90 m: quadro 19 ou 20"],
         "É uma referência para começar. Cada marca tem a sua tabela, então confira a do modelo antes de comprar.\n\nQual a sua altura e qual quadro você usa?", BIKES),
        ("Altura do selim sem erro", ["Sente na bike", "Calcanhar no pedal, embaixo", "A perna deve ficar esticada", "Com a sola, joelho dobra", "O quadril não balança"],
         "Selim baixo cansa a perna e pode incomodar o joelho. Peça pra alguém segurar a bike e faça o teste hoje.", ""),
        ("Que aro para a criança?", ["2 a 4 anos: aro 12", "4 a 6 anos: aro 16", "6 a 9 anos: aro 20", "9 a 12 anos: aro 24"],
         "A idade dá uma ideia, mas a altura manda. Sentada no selim, a criança precisa alcançar o chão com os pés. Comprar grande \"pra durar\" deixa a bike difícil de controlar.", BIKES),
        ("Qual bike é pra você?", ["MTB: terra e buraco", "Urbana: ir e voltar", "Speed: asfalto e velocidade", "Gravel: asfalto e terra", "Elétrica: subida sem sofrer"],
         "A melhor bike é a que combina com o caminho que você faz de verdade. Onde você vai usar a sua?", BIKES),
        ("Freio: qual a diferença?", ["V-brake: simples e barato", "Disco mecânico: bom na lama", "Disco hidráulico: mais macio"],
         "Pra passeio na cidade, um bom V-brake dá conta. Pra trilha e descida, disco faz diferença, e o hidráulico pede menos força na mão.", BIKES),
        ("Bike usada? Olhe isto", ["Peça a nota fiscal", "Confira o número do quadro", "Procure trincas na solda", "Gire as rodas", "Dê uma volta"],
         "Preço bom demais e vendedor sem nota são sinal de alerta: a bike pode ser roubada. Na dúvida, não compre.", ""),
        ("Sua primeira bike", ["Qual era a cor?", "Quem te deu?", "Quem te ensinou?"],
         "Bateu saudade? Conta como era a sua primeira bike. Se tiver foto, posta aqui nos comentários.", ""),
    ]),
    ("Pedal longo no calor", ["Acessórios para bike", "Roupas de ciclismo", "Bicicletas"], [
        ("O que levar no pedal longo", ["Água", "Comida", "Kit de reparo", "Celular carregado", "Documento e dinheiro"],
         "Parece óbvio até faltar um. Salve a lista e confira na noite anterior.\n\nO que não pode faltar na sua?", ACESS),
        ("Pedal no calor", ["Saia bem cedo", "Beba antes da sede", "Passe protetor solar", "Use roupa clara", "Tontura? Pare na sombra"],
         "Com esse calor, o horário faz mais diferença do que o ritmo. Se ficar tonto, com náusea ou calafrio, pare, se refresque e peça ajuda.", ""),
        ("Quanta água levar?", ["Cerca de 500 ml por hora", "No calor, mais que isso", "Goles pequenos, sempre", "Saiba onde reabastecer"],
         "É uma média: quem sua muito precisa de mais. Em pedal longo no calor, vale levar também uma bebida com sais.", ""),
        ("Pedal em grupo", ["Avise buraco e carro", "Não freie de repente", "Guarde distância", "Via estreita: fila única", "Ninguém fica pra trás"],
         "Pedalar em grupo é mais gostoso e mais seguro quando todo mundo segue as mesmas regras. Marque a sua turma.", ""),
        ("O que comer no pedal?", ["Até 1 hora: água resolve", "Mais longo: coma aos poucos", "Banana", "Paçoca", "Rapadura"],
         "Não espere a fome chegar, porque aí a perna já foi. E teste a comida em pedal curto antes de levar pro longo.\n\nQual o seu lanche de pedal?", ""),
        ("Subida sem sofrer", ["Marcha leve antes da subida", "Fique sentado", "Ritmo constante", "Olhe para a frente", "Respire fundo"],
         "O erro mais comum é trocar de marcha já no meio da subida, fazendo força. Troque antes e comece mais devagar do que você acha que precisa.", ""),
        ("Seu maior pedal", ["Até 20 km", "20 a 50 km", "50 a 100 km", "Mais de 100 km"],
         "Qual foi a maior distância que você já pedalou num dia só? Conta pra onde foi.", ""),
        ("Bike trancada do jeito certo", ["Prenda quadro e roda", "Use um ponto fixo no chão", "Escolha lugar movimentado", "Leve luzes e acessórios", "Fotografe o número do quadro"],
         "Prender só a roda é pedir pra ficar só com a roda. E guarde a foto do número do quadro: ela ajuda a provar que a bike é sua.", ACESS),
        ("Meta do próximo mês", ["2 pedais por semana", "1 pedal mais longo", "1 revisão na bike", "Chamar 1 amigo"],
         "Meta pequena e cumprida vale mais que meta grande no papel. Escreve a sua nos comentários e volta aqui no fim do mês pra contar.", ""),
    ]),
]


POSTS = [{"semana": s, "cats": cats, "titulo": t, "itens": itens, "texto": texto, "link": link}
         for s, cats, posts in SEMANAS for t, itens, texto, link in posts]
