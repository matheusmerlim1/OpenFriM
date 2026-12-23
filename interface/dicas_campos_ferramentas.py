"""Textos das dicas animadas dos campos da Mão francesa, Plataforma, Guarda-corpo e ferramentas de soldagem (22/dez);
juntados em interface.dicas_campos_textos.DICAS. Mesmo formato: rótulo → (animação, explicação). Traduções:
nucleo/idioma/{en,es}_interface_10.json (Guarda-corpo: _11)."""
from __future__ import annotations

DICAS_FERRAMENTAS: dict[str, tuple[str, str]] = {
    "Suporte da viga": ("opcao",
        "Como a viga em balanço é sustentada: por uma inclinada (escora por baixo ou tirante por cima) ou por"
        " cabos até um ponto de ancoragem (cabos só trabalham à tração)."),
    "Inclinada": ("opcao",
        "Escora por baixo da viga (trabalha comprimida) ou tirante por cima (trabalha tracionado)."),
    "Inclinação definida por": ("opcao",
        "Escolha como a inclinada é posicionada: pela altura em que ela chega na torre ou pelo ângulo com a "
        "horizontal."),
    "Altura da inclinada na torre": ("mao_alt",
        "Distância vertical (mm) entre a viga e o ponto onde a inclinada chega na torre. Típico: 0,5 a 1 vez "
        "o comprimento do braço (inclinada a 30–45°)."),
    "Ângulo com a horizontal": ("mao_ang",
        "Ângulo da inclinada com a horizontal (graus). Típico: 30° a 60°; abaixo de 30° a força na inclinada "
        "cresce muito."),
    "Encontro com a viga (da torre; 0 = ponta)": ("mao_enc",
        "Onde a inclinada encontra a viga, medido a partir da torre (mm). 0 = na ponta do braço."),
    "Início da inclinada (da raiz da viga)": ("mao_ini",
        "Recuo (mm) do pé da inclinada em relação à raiz da viga, ao longo da torre."),
    "Várias inclinadas: altura de cada": ("numero",
        "Para mais de uma inclinada: a altura de cada uma na torre (mm), separadas por ponto e vírgula. Vazio"
        " = uma só."),
    "Várias inclinadas: encontro de cada": ("numero",
        "Para mais de uma inclinada: onde cada uma encontra a viga (mm, a partir da torre), separadas por "
        "ponto e vírgula."),
    "Coluna na raiz (abaixo da viga; 0 = sem)": ("mao_col",
        "Altura (mm) de uma coluna embaixo da raiz da viga, até o apoio. 0 = sem coluna (a viga fica presa só"
        " na torre)."),
    "Comprimento do braço (sem linha)": ("mao_comp",
        "Comprimento da viga em balanço (mm) quando não há linha de esboço escolhida. Com linha, vale o "
        "comprimento da linha."),
    "Direção em planta (sem linha)": ("giro",
        "Direção do braço em planta (graus, a partir de +X) quando não há linha de esboço escolhida."),
    "Origem X (sem linha)": ("numero",
        "Coordenada X (mm) da raiz do braço quando não há linha de esboço escolhida."),
    "Origem Y (sem linha)": ("numero",
        "Coordenada Y (mm) da raiz do braço quando não há linha de esboço escolhida."),
    "Origem Z (sem linha)": ("numero",
        "Coordenada Z (mm, elevação) da raiz do braço quando não há linha de esboço escolhida."),
    "Tubos no feixe da viga": ("tubos",
        "Quantos tubos lado a lado formam a viga (feixe). Mais tubos = viga mais forte. Típico: 1 a 3."),
    "Tubos no feixe da inclinada": ("tubos",
        "Quantos tubos lado a lado formam a inclinada. Típico: 1 ou 2."),
    "Tubos na coluna": ("tubos",
        "Quantos tubos lado a lado formam a coluna da raiz."),
    "Tubos em cada pendural": ("tubos",
        "Quantos tubos formam cada pendural (tubo vertical que pendura a carga na viga)."),
    "Tubos em cada transversal": ("tubos",
        "Quantos tubos formam cada transversal (tubo atravessado sobre ou sob a viga, onde a carga apoia)."),
    "Passo entre tubos do feixe": ("largura",
        "Distância (mm) entre eixos dos tubos de um mesmo feixe. Típico: diâmetro do tubo + folga da "
        "abraçadeira (~60 mm para Ø48,3)."),
    "Pendurais (igualmente espaçados)": ("numero",
        "Quantos pendurais ao longo da viga, igualmente espaçados. 0 = sem pendural."),
    "Posição de cada pendural": ("numero",
        "Posição de cada pendural ao longo da viga (mm, a partir da torre), separadas por ponto e vírgula. "
        "Vazio = igualmente espaçados."),
    "Pendural: ponta além do feixe": ("recuo",
        "Quanto o pendural passa além do feixe da viga (mm), para a abraçadeira pegar."),
    "Transversais (ponto de carga)": ("numero",
        "Quantas transversais ao longo da viga — são os pontos onde a carga apoia. 0 = sem transversal."),
    "Transversais": ("opcao",
        "De que lado da viga ficam as transversais: por cima, por baixo ou dos dois lados do feixe."),
    "Distância entre transversais": ("comprimento",
        "Distância (mm) entre transversais vizinhas ao longo da viga."),
    "Posição de cada transversal": ("numero",
        "Posição de cada transversal (mm, a partir da torre), separadas por ponto e vírgula. Vazio = pelo "
        "espaçamento."),
    "1ª transversal: recuo da ponta": ("recuo",
        "Distância (mm) da ponta do braço até a primeira transversal."),
    "Transversal além da última mão": ("recuo",
        "Quanto a transversal passa além da última mão francesa (mm), em balanço lateral."),
    "Diagonal em planta entre as mãos": ("planta",
        "Diagonal horizontal ligando mãos francesas vizinhas, que trava o conjunto contra giro em planta: "
        "nenhuma, por cima, por baixo ou nos dois níveis."),
    "Quantidade de mãos francesas": ("numero",
        "Quantas mãos francesas iguais criar lado a lado. Típico: 2 ou mais, para apoiar uma plataforma ou "
        "transversais."),
    "Distância entre elas": ("largura",
        "Distância (mm) entre mãos francesas vizinhas. Típico: 1 000 a 2 000 mm."),
    "Repetir": ("opcao",
        "Para que lado as cópias são criadas: à esquerda, à direita (olhando para a ponta) ou centradas na "
        "linha."),
    "Faces da torre": ("opcao",
        "Mão francesa em uma face da torre ou nas duas (espelhada do outro lado)."),
    "Largura da torre (duas faces)": ("largura",
        "Distância (mm) entre as duas faces da torre, usada para espelhar a mão francesa do outro lado."),
    "Ligação na torre": ("ligacoes",
        "Como o braço se prende na torre: viga engastada e inclinada rotulada, tudo engastado, tudo rotulado,"
        " abraçadeira nas barras existentes ou sem apoio (ligar depois)."),
    "Alcance até a barra da torre": ("comprimento",
        "Distância máxima (mm) para procurar a barra existente da torre onde a abraçadeira prende."),
    "Ancoragem dos cabos X": ("numero",
        "Coordenada X (mm) do ponto de ancoragem dos cabos."),
    "Ancoragem dos cabos Y": ("numero",
        "Coordenada Y (mm) do ponto de ancoragem dos cabos."),
    "Ancoragem dos cabos Z": ("numero",
        "Coordenada Z (mm, elevação) do ponto de ancoragem dos cabos."),
    "Ancoragem: sobe a cada cabo": ("altura",
        "Com vários cabos, quanto (mm) a ancoragem de cada cabo sobe em relação à do anterior."),
    "Cabos: posição de cada": ("numero",
        "Onde cada cabo pega na viga (mm, a partir da torre), separadas por ponto e vírgula."),
    "Diâmetro do cabo": ("linga_cabo",
        "Diâmetro nominal do cabo de aço (mm). Define a rigidez axial do cabo (só tração)."),
    "Guarda-corpo: altura (0 = sem)": ("gc_alt",
        "Altura do corrimão (mm) acima da viga. 0 = sem guarda-corpo. Típico: 1 100 mm (NR-18)."),
    "Guarda-corpo: altura de cada corrimão": ("numero",
        "Altura de cada travessa do guarda-corpo (mm), separadas por ponto e vírgula. Ex.: 500; 1100."),
    "Guarda-corpo: postes": ("opcao",
        "Onde ficam os postes do guarda-corpo: só na ponta ou na ponta e na raiz."),
    "Guarda-corpo: poste recuado da ponta": ("recuo",
        "Recuo (mm) do poste do guarda-corpo em relação à ponta do braço."),
    "Altura da plataforma (acima do esboço)": ("altura",
        "Altura do piso da plataforma (mm) acima do plano do esboço (onde ficam os pés)."),
    "Altura máx. de cada nível (abaixo)": ("nivel",
        "Altura máxima (mm) de cada nível de travamento abaixo da plataforma. O programa divide a altura em "
        "níveis iguais. Típico: 2 000 mm."),
    "Montantes ao longo das longarinas": ("opcao",
        "Como os montantes são distribuídos ao longo das longarinas: vãos iguais até o máximo, distância fixa"
        " ou vão a vão."),
    "Linhas de longarina (montantes na largura)": ("opcao",
        "Como os montantes são distribuídos na largura: vãos iguais até o máximo, distância fixa ou vão a "
        "vão."),
    "Vão máx. / distância (longarinas)": ("vao",
        "Vão máximo (ou distância fixa) entre montantes ao longo das longarinas (mm). Típico: 2 000 a 2 500 "
        "mm."),
    "Vão máx. / distância (largura)": ("vao",
        "Vão máximo (ou distância fixa) entre montantes na largura (mm). Típico: 1 000 a 1 500 mm."),
    "Cada vão (longarinas)": ("numero",
        "Vão a vão ao longo das longarinas (mm, a partir do 1º canto), separados por ponto e vírgula. Ex.: "
        "2000; 2500."),
    "Cada vão (largura)": ("numero",
        "Vão a vão na largura (mm, a partir do 1º canto), separados por ponto e vírgula. Ex.: 1200; 1200."),
    "Travessas da plataforma": ("opcao",
        "Como as travessas do piso (que apoiam as pranchas) são distribuídas: por espaçamento máximo ou por "
        "quantidade em cada vão."),
    "Espaçamento máx. das travessas": ("comprimento",
        "Distância máxima (mm) entre travessas do piso. Depende do vão admissível da prancha. Típico: 1 000 a"
        " 1 200 mm."),
    "Travessas intermediárias por vão": ("numero",
        "Quantas travessas extras entre montantes, em cada vão."),
    "Pontas das travessas além do lado": ("recuo",
        "Quanto (mm) cada travessa passa além da longarina, para a abraçadeira pegar."),
    "Direção das longarinas (giro do lado maior)": ("giro",
        "Gira a direção das longarinas em planta (graus) em relação ao lado maior da plataforma."),
    "Guarda-corpo": ("opcao",
        "Guarda-corpo em volta da plataforma: com ou sem."),
    "Corrimão acima do piso": ("gc_alt",
        "Altura do corrimão (mm) acima do piso da plataforma. Típico: 1 100 a 1 200 mm."),
    "Travessão intermediário (0 = sem)": ("gc_trav",
        "Altura do travessão do meio (mm) acima do piso. 0 = sem. Típico: metade da altura do corrimão."),
    "Rodapé em tubo (0 = sem)": ("gc_rod",
        "Altura do tubo de rodapé (mm) acima do piso. 0 = sem rodapé em tubo."),
    "Diagonais nas faces externas": ("diagonais",
        "Desenho das diagonais nas faces de fora da estrutura que sustenta a plataforma (ex.: zigue-zague, "
        "todas no mesmo sentido, sem)."),
    "Recuo": ("tampa_recuo",
        "Distância (mm) da tampa para dentro a partir da ponta da barra. 0 = rente à ponta."),
    "Perna do filete": ("solda_perna",
        "Perna (lado) do cordão de solda de filete (mm). Típico: 0,7 vez a menor espessura ligada, mínimo 3–6"
        " mm."),
    "Esboço do corte": ("opcao",
        "Esboço com os contornos fechados que serão cortados na chapa. Deve estar num plano paralelo à chapa;"
        " o corte atravessa toda a espessura."),
    "Parafuso": ("furo_parafuso",
        "Parafuso do furo: o diâmetro do furo vem da folga normal ISO 273 (ex.: M20 → 22 mm). 'Outro "
        "diâmetro' libera o campo abaixo."),
    "Diâmetro do furo": ("furo_d",
        "Diâmetro do furo (mm). Com parafuso escolhido, vem da tabela de folga; senão, digite."),
    "Distância": ("chanfro_d",
        "Tamanho do chanfro (mm) medido ao longo de cada lado a partir do canto."),
    "Posição": ("reforco_pos",
        "Onde fica o reforço (mão de reforço) no perfil: no centro (alma), na mesa de cima, na de baixo ou "
        "dos dois lados."),
    "Lado da espessura": ("reforco_lado",
        "Para que lado a espessura da chapa de reforço cresce a partir do plano de referência: no meio, para "
        "cima ou para baixo."),
    "d1 — perna na 1ª barra": ("reforco_d1",
        "Comprimento (mm) do reforço ao longo da 1ª barra, a partir do canto."),
    "d2 — perna na 2ª barra": ("reforco_d2",
        "Comprimento (mm) do reforço ao longo da 2ª barra, a partir do canto."),
    "d3 — ponta da perna 1": ("reforco_d3",
        "Largura (mm) da ponta reta do reforço na extremidade da perna 1 (forma poligonal)."),
    "d4 — ponta da perna 2": ("reforco_d4",
        "Largura (mm) da ponta reta do reforço na extremidade da perna 2 (forma poligonal)."),
    "Chanfro do canto": ("reforco_ch",
        "Recorte (mm) no canto interno do reforço, para passar o cordão de solda das barras."),
    "Raio da borda": ("reforco_raio",
        "Raio (mm) da borda livre do reforço quando a forma é curva."),
    "Altura do guarda-corpo (corrimão)": ("gc_alt",
        "Altura do corrimão (mm) acima da linha do piso, medida na vertical (na escada: acima da linha inclinada, "
        "com o corrimão paralelo a ela). Típico: 1 100 a 1 200 mm."),
    "Comprimento máximo entre postes": ("gc_postes",
        "Vão máximo (mm) entre postes, medido ao longo da linha (na escada, na inclinação). Cada trecho reto da "
        "linha é dividido em vãos iguais, sem passar deste valor; sempre há poste nas pontas e nos cantos. Os "
        "postes ficam sempre na vertical. Típico: 1 500 a 2 000 mm."),
    "Travessas: altura de cada (vazio = meia altura; 0 = sem)": ("gc_trav",
        "Altura de cada travessa intermediária (mm acima do piso), separadas por ponto e vírgula. Vazio = uma "
        "na meia altura do corrimão; 0 = sem travessa. Ex.: 400; 750."),
    "Rodapé: altura (0 = sem)": ("gc_rod",
        "Altura (mm) do rodapé junto ao piso; o eixo da peça fica na metade. 0 = sem rodapé. Típico: 150 a "
        "200 mm."),
    "Afastamento da linha (+ esquerda, − direita)": ("recuo",
        "Desloca o guarda-corpo em planta (mm) em relação à linha: + para a esquerda de quem anda do início "
        "para o fim da linha, − para a direita. 0 = postes sobre a linha."),
    "Criar linha: pontos X; Y; Z (separe com /)": ("linha",
        "Cria a linha do piso aqui mesmo: os pontos (mm) separados por barra, ex.: 0; 0; 0 / 6000; 0; 0. "
        "Clicar em nós ou barras na vista também acrescenta pontos. No ✓ viram linhas do esboço."),
    "Apoio no pé dos postes": ("fixacao",
        "Apoio criado no pé de cada poste: nenhum (poste sobre uma barra fica ligado nela), rotulado ou "
        "engastado. Só vale como estrutura."),
    "Na análise": ("opcao",
        "Como estrutura: cria as barras (postes, corrimão, travessas). Só como peso: nenhuma barra — o peso dos "
        "perfis por metro de linha vira carga distribuída nas barras sob a linha, no peso próprio; o trecho sem "
        "barra embaixo vai como carga concentrada nos apoios mais próximos ao longo da linha. Ao tirar os postes, "
        "a viga que eles partiam volta a ser uma barra só."),
}
