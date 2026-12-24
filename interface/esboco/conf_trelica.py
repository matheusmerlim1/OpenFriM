"""Campos do PropertyManager da Treliça, Torre, Andaime, Contraventamento e Cabo (interface/esboco/acoes_trelica):
nome, texto, tipo, valor padrão e faixa/opções de cada campo — separados das ações (r22)."""
from __future__ import annotations

from nucleo import andaime as A
from nucleo import ligar_features as LF
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from nucleo import trelica_orientar as TO

_MM = (10.0, 1e6, " mm", 1)
_SIM_NAO = {True: "Diagonais e montantes rotulados nas pontas", False: "Tudo soldado (ligações rígidas)"}
FORMAS = {"grade": "Retângulo em planta (grade de vãos)", "envolve": "Em volta de um objeto (pilar, coluna…)"}


_EXC = (-1000.0, 1000.0, " mm", 1)
_DICA_PERFIL = ('Perfil do catálogo (digite um trecho para filtrar) ou paramétrico em mm/pol: U 3"x1.1/2"x1/8", '
                'L 1.1/2"x1/8", 2L 1.1/2"x1/8"+8, 2LU 1.1/2"x1/8" (2 L soldadas em U), SHS 50x3, '
                'TUBO 48.3x3.2, CHATA 50x6')


def _perfis(papeis) -> list[tuple]:
    """Por função: perfil (catálogo ou paramétrico), orientação (automática + giro), ponto no nó e excentricidade
    (nucleo/trelica_orientar.py) — orientação e ponto só valem para perfil aberto (campos_trelica habilita)."""
    out = []
    for p, r in papeis:
        out += [(f"p_{p}", f"{r} — perfil", "secao", T3.PADRAO[f"p_{p}"], None),
                (f"g_{p}", f"{r} — orientação", "opcao", 0.0, TO.GIROS),
                (f"i_{p}", f"{r} — ponto no nó", "opcao", "eixo", TO.INSERCAO),
                (f"e_{p}", f"{r} — excentricidade (+ para fora da face)", "num", 0.0, _EXC),
                (f"l2_{p}", f"{r} — deslocamento no eixo local 2", "num", 0.0, _EXC),
                (f"l3_{p}", f"{r} — deslocamento no eixo local 3", "num", 0.0, _EXC)]
    return out


CONF_TRELICA = {
    "trelica": ("Treliça (N tubos)", "Clique nas linhas do esboço que viram treliça (clique de novo tira). Cada "
                "linha é o eixo da treliça. Linha que já é treliça abre para editar.",
                [("ref_h", "Posição da treliça na linha", "opcao", "centro", TG.REF_H),   # no alto (22/dez)
                 ("tubos", "Tubos na seção (2 plana, 3 triângulo, 4 retângulo, 5+ polígono)", "num", 3,
                  (1.0, 20.0, "", 0)),
                 ("b0", "Largura no início", "num", T3.PADRAO["b0"], _MM),
                 ("h0", "Altura no início", "num", T3.PADRAO["h0"], _MM),
                 ("b1", "Largura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 1)),
                 ("h1", "Altura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 1)),
                 ("painel", "Comprimento do painel", "num", T3.PADRAO["painel"], _MM),
                 ("padrao", "Diagonais", "opcao", "x", TG.PADROES),
                 ("rot", "Giro da seção", "num", 0.0, (-180.0, 180.0, " °", 1)),
                 ("faces_d", "Faces com diagonal (3+ banzos)", "opcao", "todas", TG.FACES),
                 ("planta", "Travamento em planta (4+ banzos)", "opcao", "nenhum", TG.PLANTA),
                 ("planta_n", "Planta a cada N painéis", "num", 1.0, (1.0, 1000.0, "", 0)),
                 ("pontas", "Pontas", "opcao", "ambas", TG.PONTAS),
                 ("mont_pontas", "Montantes nas pontas", "opcao", True, _SIM_NAO),
                 ("recuo0", "Recuo no início (− = balanço)", "num", 0.0, (-1e5, 1e5, " mm", 1)),
                 ("recuo1", "Recuo no fim (− = balanço)", "num", 0.0, (-1e5, 1e5, " mm", 1)),
                 ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
                + _perfis((("banzo", "Banzos"), ("montante", "Montantes"), ("diagonal", "Diagonais"),
                           ("planta", "Travamento em planta")))),
    "torre": ("Torre (planta)", "Clique numa linha do contorno fechado em planta (ex.: o retângulo) — ou escolha as "
              "linhas uma a uma (2 lados ou as 4, sem precisar se tocarem): cada canto vira um pilar e a torre sobe "
              "com a altura dada. Contorno que já é torre abre para editar.",
              [("altura", "Altura", "num", T3.PADRAO["altura"], _MM),
               ("painel", "Altura de cada nível", "num", T3.PADRAO["painel"], _MM),
               ("padrao", "Diagonais nas faces", "opcao", "x", TG.PADROES),
               ("faces_d", "Faces com diagonal", "opcao", "todas", TG.FACES),
               ("planta", "Contraventamento em planta", "opcao", "nenhum", TG.PLANTA),
               ("planta_n", "Planta a cada N painéis", "num", 1.0, (1.0, 1000.0, "", 0)),
               ("apoio", "Pés da torre", "opcao", "nenhum", T3.APOIOS_BASE),
               ("inverter", "Sentido", "opcao", False, {False: "Sobe (normal do plano)", True: "Desce"}),
               ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
              + _perfis((("banzo", "Pilares"), ("montante", "Horizontais"), ("diagonal", "Diagonais"),
                         ("planta", "Planta")))),
    "andaime": ("Andaime", "Clique numa linha do retângulo em planta — ou escolha as linhas do esboço uma a uma "
                "(2 lados opostos, 2 a partir de um canto ou as 4; não precisam se tocar): vira andaime com montantes "
                "em cada vão, "
                "longarinas, travessas e diagonais por nível. Depois: Ajustar/Remover/Incluir tubo. Andaime que já "
                "existe (ou qualquer tubo dele) abre para editar.",
                [("forma", "Forma", "opcao", "grade", FORMAS),             # envolve: interface/esboco/acoes_envolve.py
                 ("altura", "Altura", "num", T3.PADRAO["altura"], _MM),
                 ("nivel", "Altura de cada nível", "num", T3.PADRAO["nivel"], _MM),
                 ("modo_c", "Pilares no comprimento", "opcao", "iguais", A.MODOS_VAO),
                 ("vao_c", "Vão máx. / distância (compr.)", "num", T3.PADRAO["vao_c"], _MM),
                 ("vaos_c", "Cada vão (compr.)", "texto", "", "ex.: 2000; 2500; 3000 (mm, a partir do 1º canto)"),
                 ("modo_l", "Pilares na largura", "opcao", "iguais", A.MODOS_VAO),
                 ("vao_l", "Vão máx. / distância (larg.)", "num", T3.PADRAO["vao_l"], _MM),
                 ("vaos_l", "Cada vão (larg.)", "texto", "", "ex.: 600; 600 (mm, a partir do 1º canto)"),
                 ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
                 ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
                 ("diagonais", "Diagonais nas faces", "opcao", "zigue", A.DIAGONAIS),
                 ("faces", "Faces com diagonal", "opcao", "todas", A.FACES),
                 ("ponta", "Pontas além do montante", "num", 0.0, (0.0, 5000.0, " mm", 1)),
                 ("mont_topo", "Montantes acima do último nível", "num", 0.0, (0.0, 1e5, " mm", 1)),
                 ("n_long", "Tubos em cada longarina", "num", 1, (1.0, 20.0, "", 0)),
                 ("n_trav", "Tubos em cada travessa", "num", 1, (1.0, 20.0, "", 0)),
                 ("n_long_topo", "Longarina do topo (0 = igual)", "num", 0, (0.0, 20.0, "", 0)),
                 ("n_trav_topo", "Travessa do topo (0 = igual)", "num", 0, (0.0, 20.0, "", 0)),
                 ("trav_topo", "Travessa do topo", "opcao", "cima", A.TRAV_TOPO),
                 ("planta", "Diagonal em planta", "opcao", "nenhum", A.PLANTA),
                 ("base", "Pé", "opcao", True, {True: "Longarinas e travessas no pé", False: "Pé livre"}),
                 ("apoio", "Apoio dos montantes", "opcao", "rotula", T3.APOIOS_BASE),
                 ("rotuladas", "Ligações", "opcao", True, {True: "Braçadeiras rotuladas (montante contínuo)",
                                                          False: "Tudo rígido"}),
                 ("afastados", "Tubos", "opcao", True, {True: "Afastados, ligados por abraçadeira (como na obra)",
                                                       False: "No mesmo nó (eixos se cruzam)"}),
                 ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES)]),
    "contrav": ("Contraventamento", "Clique em DUAS linhas do esboço (ex.: dois pilares): horizontais e diagonais "
                "entre elas, divididas no mesmo nº de painéis. A mesma linha pode ter vários (um em cada face); para "
                "editar um que já existe, clique num tubo dele (diagonal ou horizontal).",
                [("painel", "Distância máx. entre horizontais", "num", 2000.0, _MM),
                 ("diagonais", "Diagonais", "opcao", "x", A.DIAGONAIS),
                 ("horiz", "Horizontais", "opcao", "todas", A.HORIZONTAIS),
                 ("linhas_tubo", "As duas linhas", "opcao", False, {False: "Já são membros (só o contraventamento)",
                                                                   True: "Criar também como tubo"}),
                 ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
                 ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
                 ("rotuladas", "Ligações", "opcao", True, {True: "Rotuladas nas pontas", False: "Rígidas"}),
                 ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES)]),
    "cabo": ("Cabo (só tração)", "Clique nas linhas do esboço ou nas barras que são cabos (estais, cabo de içamento). "
             "Na análise o cabo comprimido fica frouxo e sai do cálculo. Use o E do cabo dado pelo fabricante.",
             [("diametro", "Diâmetro do cabo", "num", 20.0, (1.0, 500.0, " mm", 1)),
              ("E", "Módulo E (0 = o do aço)", "num", 0.0, (0.0, 3e5, " MPa", 0))]),
}
TIPOS = {"trelica": "linha", "torre": "torre", "andaime": "andaime", "contrav": "contrav"}


def valores_inteiros(pfs, inteiros) -> dict:
    """Valores do PropertyManager com os campos `inteiros` convertidos para int (mão francesa e pega viga: a mesma
    conta que _valores_mao e _valores_pv repetiam — organização r23)."""
    v = pfs.valores()
    for k in inteiros:
        v[k] = int(v[k])
    return v
