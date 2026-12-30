"""Textos das dicas animadas dos campos de configuração (pedido de 22/dez: "gere aquela animação para se o mouse
ficar parado em alguma configuração de perfil, treliça, qualquer configuração — igual fez com a barra de cima").

Um lugar só para manter: DICAS[rótulo em português] = (animação, explicação). O rótulo é o texto do QLabel/caixa
como está no código (em inglês/espanhol o Qt devolve o original em português — interface.idioma_qt); a explicação
diz o que o parâmetro faz, a unidade e um valor típico. Traduções: nucleo/idioma/{en,es}_interface_08.json.
Animações (interface.dica_campo_anim): comprimento, altura, largura, planta, pontas, montantes, linha, diagonais,
giro, recuo, perfil, insercao, excentricidade, tubos, ligacoes, nivel, vao, fixacao, opcao, numero.

Campos de perfil por função ("Banzos — perfil", "Pilares — orientação"…): SUFIXOS, para qualquer função."""
from __future__ import annotations

from interface.dicas_campos_ferramentas import DICAS_FERRAMENTAS
from interface.dicas_campos_concreto import DICAS_CONCRETO
from interface.dicas_campos_lingas import DICAS_LINGAS
from interface.dicas_campos_sapata import DICAS_SAPATA
from interface.dicas_campos_otimizada import DICAS_OTIMIZADA

DICAS: dict[str, tuple[str, str]] = {
    "Tubos na seção (2 plana, 3 triângulo, 4 retângulo, 5+ polígono)": ("tubos",
        "Quantos banzos (tubos longitudinais) a seção tem: 2 = treliça plana em pé, 3 = triangular, 4 = "
        "retangular, 5 ou mais = polígono. Típico: 3 ou 4 para lança e pau de carga."),
    "Largura no início": ("largura",
        "Largura b da seção no início da linha (mm), de eixo a eixo dos banzos de baixo. Só vale com 3 ou mais "
        "banzos. Típico: 300 a 1 000 mm."),
    "Altura no início": ("altura",
        "Altura h da seção no início da linha (mm), de eixo a eixo do banzo de baixo ao de cima. Típico: 1/10 "
        "a 1/15 do vão."),
    "Largura no fim (0 = igual)": ("largura",
        "Largura b no fim da linha (mm). Diferente da do início, a treliça fica afunilada; 0 = a mesma do início."),
    "Altura no fim (0 = igual)": ("altura",
        "Altura h no fim da linha (mm). Diferente da do início, a treliça fica afunilada; 0 = a mesma do início."),
    "Comprimento do painel": ("comprimento",
        "Distância entre montantes ao longo do banzo (mm). O programa divide a linha num nº inteiro de painéis "
        "iguais, o mais perto deste valor. Típico: perto da altura da seção (diagonal a ~45°)."),
    "Diagonais": ("diagonais",
        "Desenho das diagonais em cada painel: X, Warren (alternadas), simples, Pratt ou Howe. X é a mais "
        "rígida; Warren usa menos barras."),
    "Giro da seção": ("giro",
        "Gira a seção inteira em torno da linha do esboço (graus). Ex.: 180° põe o banzo único da seção "
        "triangular embaixo."),
    "Faces com diagonal (3+ banzos)": ("diagonais",
        "Quais faces da treliça levam diagonais: todas, só as laterais (em pé) ou só a de cima e a de baixo."),
    "Travamento em planta (4+ banzos)": ("planta",
        "X dentro da seção (no plano do montante) que trava o quadro contra distorção: nenhum, nas pontas, em "
        "todos os painéis ou a cada N painéis. Só com 4 ou mais banzos."),
    "Planta a cada N painéis": ("planta",
        "Com o travamento \"a cada N painéis\": o X em planta entra a cada N painéis (e sempre no fim). Ex.: 2 "
        "= em painéis alternados."),
    "Pontas": ("pontas",
        "Fechadas: os banzos convergem para a ponta da linha (pino do pé/cabeça da lança) — é por ali que a "
        "treliça se liga ao resto. Abertas: os banzos param na seção."),
    "Montantes nas pontas": ("montantes",
        "Põe (ou tira) os montantes da primeira e da última seção. Sem eles, as pontas ficam só com banzos e "
        "diagonais."),
    "Posição da treliça na linha": ("linha",
        "Onde a linha desenhada fica na treliça: centralizada (no eixo, altura dividida), alinhada ao banzo "
        "inferior (a treliça fica em cima da linha) ou ao banzo superior (a treliça fica embaixo)."),
    "Recuo no início (− = balanço)": ("recuo",
        "A primeira seção começa este tanto depois do início da linha (mm); negativo = passa da ponta em balanço."),
    "Recuo no fim (− = balanço)": ("recuo",
        "A última seção termina este tanto antes do fim da linha (mm); negativo = passa da ponta em balanço."),
    "Ligações": ("ligacoes",
        "Como as barras se ligam nos nós: rotuladas (só força axial nas diagonais e montantes, como pino ou "
        "abraçadeira) ou rígidas (soldadas, transmitem momento)."),
    "Altura": ("altura",
        "Altura total da torre ou do andaime (mm), medida a partir do contorno em planta."),
    "Altura de cada nível": ("nivel",
        "Distância vertical entre níveis de horizontais/longarinas (mm). A altura é dividida em níveis iguais, "
        "de no máximo este valor. Típico no andaime: 2 000 mm."),
    "Diagonais nas faces": ("diagonais",
        "Desenho das diagonais nas faces: X, zigue-zague (alternadas) ou sem diagonais."),
    "Faces com diagonal": ("diagonais",
        "Em quais faces entram as diagonais: todas, só as externas ou também as linhas internas."),
    "Contraventamento em planta": ("planta",
        "X horizontal dentro do contorno da torre: nenhum, na base e no topo, em todos os níveis ou a cada N "
        "níveis."),
    "Pés da torre": ("fixacao",
        "Apoio criado nos pés: nenhum (a torre fica sobre outra peça), rotulado (pino) ou engastado."),
    "Sentido": ("altura",
        "Para que lado a torre cresce a partir do contorno: na normal do plano (sobe) ou ao contrário (desce)."),
    "Forma": ("opcao",
        "Forma da peça: no Andaime, retângulo em planta (grade de vãos) ou em volta de um objeto; no Editar "
        "perfil, o tipo da seção (I, U, L, tubo, caixa…)."),
    "Pilares no comprimento": ("vao",
        "Como os montantes se distribuem no lado comprido: vãos iguais até o máximo, uma distância própria "
        "repetida ou a lista de cada vão."),
    "Vão máx. / distância (compr.)": ("vao",
        "Lado comprido: vão máximo entre montantes (vãos iguais) ou a distância repetida (mm). Típico: 2 500 mm."),
    "Cada vão (compr.)": ("vao",
        "Lado comprido: a distância de cada vão, a partir do 1º canto (mm, separados por ;). O que faltar vira "
        "mais um vão."),
    "Pilares na largura": ("vao",
        "Como os montantes se distribuem no lado curto: vãos iguais até o máximo, uma distância própria "
        "repetida ou a lista de cada vão."),
    "Vão máx. / distância (larg.)": ("vao",
        "Lado curto: vão máximo entre montantes (vãos iguais) ou a distância repetida (mm). Típico: 700 a 1 200 mm."),
    "Cada vão (larg.)": ("vao",
        "Lado curto: a distância de cada vão, a partir do 1º canto (mm, separados por ;)."),
    "Diâmetro do tubo": ("sec_D",
        "Diâmetro externo do tubo (mm). Andaime tubular: 48,3 mm."),
    "Parede do tubo": ("sec_t",
        "Espessura da parede do tubo (mm). Andaime tubular: 3,2 mm (aço) ou 4,0 mm (alumínio)."),
    "Pontas além do montante": ("recuo",
        "Quanto as longarinas e travessas passam do último montante (mm), como na obra. 0 = param no montante."),
    "Montantes acima do último nível": ("altura",
        "Os montantes sobem este tanto acima do último nível (mm) — guarda-corpo ou ligação com a peça de cima."),
    "Tubos em cada longarina": ("tubos",
        "Quantos tubos juntos (feixe) formam cada longarina. 1 = tubo simples."),
    "Tubos em cada travessa": ("tubos",
        "Quantos tubos juntos (feixe) formam cada travessa. 1 = tubo simples."),
    "Longarina do topo (0 = igual)": ("tubos",
        "Tubos juntos na longarina do último nível; 0 = o mesmo dos outros níveis."),
    "Travessa do topo (0 = igual)": ("tubos",
        "Tubos juntos na travessa do último nível; 0 = o mesmo dos outros níveis."),
    "Travessa do topo": ("opcao",
        "No último nível, a travessa fica por cima ou por baixo da longarina."),
    "Diagonal em planta": ("planta",
        "Diagonais horizontais no plano dos níveis, para travar o andaime em planta."),
    "Pé": ("fixacao",
        "Com longarinas e travessas também no pé (rodapé de travamento) ou com o pé livre."),
    "Apoio dos montantes": ("fixacao",
        "Apoio criado no pé de cada montante: rotulado (sapata), engastado ou nenhum (fica sobre outra peça)."),
    "Tubos": ("ligacoes",
        "Afastados: cada tubo no seu eixo, ligado por abraçadeira (como na obra). No mesmo nó: os eixos se cruzam."),
    "Outras peças": ("ligacoes",
        "Se os tubos novos se ligam às barras que já existem no modelo onde se tocam."),
    "Distância máx. entre horizontais": ("nivel",
        "Distância máxima entre as horizontais do contraventamento (mm); as duas linhas são divididas no mesmo "
        "nº de painéis."),
    "Horizontais": ("opcao",
        "Quais horizontais entram entre as duas linhas: todas, só nas pontas ou nenhuma."),
    "As duas linhas": ("opcao",
        "As duas linhas escolhidas já são membros (só o contraventamento é criado) ou viram tubo também."),
    "Diâmetro do cabo": ("perfil",
        "Diâmetro nominal do cabo de aço (mm). A área vem do diâmetro; use o E do fabricante."),
    "Módulo E (0 = o do aço)": ("numero",
        "Módulo de elasticidade do cabo (MPa). Cabo de aço: ~100 000 a 120 000 MPa; 0 = o do aço (200 000 MPa)."),
    "Tubos juntos (feixe)": ("tubos",
        "Quantos tubos juntos formam a barra (feixe): área e inércias somadas numa barra só."),
    "Material": ("opcao",
        "Aço/material da barra (E, G, fy, fu, densidade). O mesmo perfil em outro material vira outra seção."),
    "Norma": ("opcao",
        "Catálogo ou norma de onde vem o perfil (ou a carga), ex.: AISC, Gerdau, EN."),
    "Tipo": ("opcao",
        "Família do perfil: I/W, U, cantoneira, tubo redondo, tubo quadrado, chapa…"),
    "Rotação": ("giro",
        "Gira o perfil em torno do eixo da barra (graus). 90° deita um I; os botões põem 0, 90, 180 e 270°."),
    "Tubos na linha": ("tubos",
        "Andaime: quantos tubos juntos (feixe) a linha vira, numa barra só."),
    "Diâmetro": ("sec_D",
        "Diâmetro externo (mm). Tubo de andaime: 48,3 mm."),
    "Parede": ("sec_t",
        "Espessura da parede do tubo (mm). Tubo de andaime: 3,2 mm."),
    "G1 (no grupo)": ("numero",
        "Folga entre os perfis dentro do mesmo grupo, no canto (mm)."),
    "G2 (outros)": ("numero",
        "Folga entre este grupo e os outros grupos, no canto (mm)."),
    "Espelhar": ("giro",
        "Espelha o perfil na horizontal e/ou na vertical (ex.: abas de um U ou de uma cantoneira para o outro "
        "lado)."),
    "Seção": ("opcao",
        "Seção de área que já existe no modelo, ou uma nova com o tipo e a espessura abaixo."),
    "Tipo (seção nova)": ("opcao",
        "Comportamento da área nova: só carga, diafragma rígido, corpo rígido, membrana, placa ou casca."),
    "Espessura": ("numero",
        "Espessura da chapa/casca (mm). Dá a rigidez e o peso próprio da área."),
    "q": ("numero",
        "Carga distribuída na área (kN/m²), no padrão escolhido. Ex.: piso de passarela 2,5 a 5 kN/m²."),
    "Direção": ("opcao",
        "Direção da carga de área: gravidade (−Z global) ou um eixo global/local."),
    "Padrão": ("opcao",
        "Padrão de carga (load pattern) onde a carga vai: escolha um ou digite um nome novo."),
    "Fixação": ("fixacao",
        "Como a cinta/cabo prende nas pontas (rotulada ou rígida)."),
    "Rigidez axial EA": ("numero",
        "Rigidez axial da cinta (kN): E × A. Só trabalha à tração."),
    "Ângulo": ("giro",
        "Ângulo de giro do perfil das barras escolhidas (graus): somado ao atual ou o mesmo em todas."),
    "Inserção": ("insercao",
        "Ponto da seção que fica na linha do esboço (centroide, topo, canto…), como o Localizar perfil do "
        "SOLIDWORKS."),
    "Carga": ("opcao",
        "Carga da norma escolhida (ex.: classe de serviço do andaime) aplicada nos nós/barras escolhidos."),
    "Nome do perfil novo": ("numero",
        "Nome da seção nova criada com as medidas abaixo (o perfil original não muda)."),
    "Altura d": ("sec_d",
        "Altura total d do perfil (mm), de face a face das mesas."),
    "Largura b": ("sec_b",
        "Largura b da mesa (mm)."),
    "Espessura da mesa tf": ("sec_tf",
        "Espessura tf da mesa (mm)."),
    "Espessura da alma tw": ("sec_tw",
        "Espessura tw da alma (mm)."),
    "Raio de concordância r": ("sec_r",
        "Raio r da concordância entre alma e mesa (mm)."),
    "Diâmetro externo D": ("sec_D",
        "Diâmetro externo D do tubo (mm)."),
    "Parede t": ("sec_t",
        "Espessura t da parede do tubo (mm)."),
    "Diâmetro D": ("sec_D",
        "Diâmetro D da barra redonda (mm)."),
    "Raio externo dos cantos r": ("sec_rr",
        "Raio r externo dos cantos do tubo quadrado/retangular (mm)."),
    "Espessura da aba horizontal tf": ("sec_L_tf",
        "Espessura tf da aba horizontal da cantoneira (mm)."),
    "Espessura da aba vertical tw": ("sec_L_tw",
        "Espessura tw da aba vertical da cantoneira (mm)."),
}

for _k, _v in DICAS_FERRAMENTAS.items():                   # Mão francesa, Plataforma e soldagem (22/dez)
    DICAS.setdefault(_k, _v)
for _k, _v in DICAS_LINGAS.items():                        # campos da linga (22/dez)
    DICAS.setdefault(_k, _v)
from interface.dicas_campos_casca import GERAIS as _CASCA  # noqa: E402 — Configurar cascas… (casca-4, 29/dez)
for _k, _v in _CASCA.items():
    DICAS.setdefault(_k, _v)
for _k, _v in DICAS_CONCRETO.items():                      # concreto: pilar, viga, laje, material (22/dez)
    DICAS.setdefault(_k, _v)
for _k, _v in DICAS_SAPATA.items():                        # campos da sapata (22/dez)
    DICAS.setdefault(_k, _v)
for _k, _v in DICAS_OTIMIZADA.items():                    # Análise otimizada (22/dez)
    DICAS.setdefault(_k, _v)
from interface.dicas_campos_base import DICAS_BASE  # noqa: E402 — placa de base do chumbador (29/dez)
for _k, _v in DICAS_BASE.items():
    DICAS.setdefault(_k, _v)

SUFIXOS: dict[str, tuple[str, str]] = {
    "perfil": ("perfil",
        "Perfil destas barras: do catálogo (digite um trecho para filtrar) ou paramétrico (ex.: TUBO 48.3x3.2, "
        "L 1.1/2\"x1/8\", U 3\"x1.1/2\"x1/8\")."),
    "orientação": ("giro",
        "Só perfil aberto (U, cantoneira, tê, I): para onde ficam as abas — automática (para fora da seção) ou "
        "girada 90°, 180°, 270°."),
    "ponto no nó": ("insercao",
        "Só U/cantoneira: que ponto do perfil fica no nó — o eixo (centroide) ou o vértice/dorso (b × h viram "
        "medidas externas)."),
    "excentricidade (+ para fora da face)": ("excentricidade",
        "Afasta estas barras do eixo do nó (mm), + para fora da face. Cria o momento da ligação excêntrica."),
    "deslocamento no eixo local 2": ("excentricidade",
        "Desloca estas barras no eixo local 2 do perfil (mm), sem girar."),
    "deslocamento no eixo local 3": ("excentricidade",
        "Desloca estas barras no eixo local 3 do perfil (mm), sem girar."),
}


def dica(rotulo: str) -> tuple[str, str] | None:
    """(animação, explicação) do rótulo — exato ou "<função> — <sufixo>"; None sem dica."""
    r = " ".join(str(rotulo or "").replace("&", "").split()).rstrip(":").strip()
    if r in DICAS:
        return DICAS[r]
    if " — " in r:
        return SUFIXOS.get(r.split(" — ", 1)[1])
    return None
