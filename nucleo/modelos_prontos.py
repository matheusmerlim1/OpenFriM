"""Modelos prontos para o "Novo" (como o New Model do SAP2000): o usuário escolhe o tipo de estrutura, as dimensões, os
perfis e os apoios, e o programa gera nós, barras, seções, apoios, padrões de carga (DEAD com peso próprio e a
sobrecarga) e as combinações — pronto para rodar.

Sobrecarga pela norma: escada, escada marinheiro, passarela, plataforma, galpão e pipe rack trazem a carga mínima da
norma escolhida, e o padrão de carga leva o nome da norma (ex.: SC_ISO14122-2, SC_NBR8800-B5.1, PO_N-2891). Valores e
itens conferidos no texto das normas (Projeto Uva: ISO 14122-2 4.2.5, ISO 14122-3 4.7.1/4.7.2, ABS Ergonomic
Notations Sec. 4 2.2.2/3.2, DNV-OS-C101 Ch.2 Sec.2 Tab. 1, NBR 8800 B.5.1, Petrobras N-2891 6.1).

Unidades: as dimensões entram em metros (como se digita) e as cargas em kN/m ou kN; o modelo fica em N e mm.
Eixo Z para cima; estruturas planas ficam no plano XZ.
"""

from __future__ import annotations
import numpy as np
from nucleo.conversor_sap import DIRECOES, CargaPonto, Padrao  # noqa: F401 (reexportado)
from nucleo.modelador import (APOIOS, adicionar_barra, adicionar_no, carga_distribuida, carga_nodal, catalogo,  # noqa: F401 (reexportado)
    definir_apoio, definir_combinacao, definir_rotulas, novo_modelo, secao_para)
from nucleo.prontos.base import (  # noqa: F401
    CATEGORIAS_N2891,
    MANUAL,
    Modelo,
    NORMAS_ESCADA,
    NORMAS_MARINHEIRO,
    NORMAS_PASSARELA,
    NORMAS_PLATAFORMA,
    NORMAS_TELHADO,
    Param,
    ROTULA_I,
    ROTULA_J,
    TIPOS_APOIO,
    TIPOS_TRELICA,
    T_DNV,
    _apoio,
    _barra,
    _carregamento,
    _meio,
    _pontual,
    _sec,
    _secao_chapa,
    _secao_redonda,
    _sobrecarga,
    fs_n2891)
from nucleo.prontos.estruturas import galpao, portico_plano, predio, trelica_plana, viga_continua
from nucleo.prontos.acessos import escada, escada_marinheiro, passarela, pipe_rack, plataforma


def _perfil(chave, rotulo, padrao):
    return Param(chave, rotulo, "perfil", padrao)


MODELOS = [
    Modelo("branco", "Em branco", "Começar do zero: desenhe as barras no esboço ou digite os nós.", [], None),
    Modelo("viga", "Viga contínua", "Viga com n vãos iguais, apoiada nas pontas e nos apoios intermediários.",
           [Param("vaos", "Nº de vãos", "int", 3, 1, 50), Param("vao", "Vão", "float", 6.0, 0.1, 200, unidade="m"),
            _perfil("perfil", "Perfil", "W310X38.7"),
            Param("q", "Sobrecarga (LIVE)", "float", 10.0, 0, 1e4, unidade="kN/m")], viga_continua),
    Modelo("trelica", "Treliça plana", "Treliça Pratt, Howe ou Warren com banzos paralelos, diagonais e montantes "
           "rotulados, fixa numa ponta e com rolete na outra; carga nos nós do banzo superior.",
           [Param("tipo", "Tipo", "escolha", "Pratt", opcoes=TIPOS_TRELICA),
            Param("paineis", "Nº de painéis", "int", 6, 2, 100),
            Param("painel", "Largura do painel", "float", 2.0, 0.1, 50, unidade="m"),
            Param("altura", "Altura", "float", 2.0, 0.1, 50, unidade="m"),
            _perfil("banzo", "Perfil dos banzos", "W150X22.5"), _perfil("diagonal", "Perfil de diagonais/montantes",
                                                                         "W150X13.5"),
            Param("P", "Carga por nó (LIVE)", "float", 20.0, 0, 1e5, unidade="kN")], trelica_plana),
    Modelo("portico", "Pórtico plano", "Pórtico de vários vãos e pavimentos no plano XZ (travado fora do plano).",
           [Param("vaos", "Nº de vãos", "int", 2, 1, 50), Param("vao", "Vão", "float", 6.0, 0.1, 100, unidade="m"),
            Param("pavimentos", "Nº de pavimentos", "int", 2, 1, 100),
            Param("pe_direito", "Pé-direito", "float", 3.5, 0.1, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"), _perfil("viga", "Perfil das vigas", "W310X38.7"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("q", "Sobrecarga nas vigas (LIVE)", "float", 10.0, 0, 1e4, unidade="kN/m")], portico_plano),
    Modelo("predio", "Prédio (pórtico 3D)", "Grade de pilares com vigas nas duas direções em cada piso; "
           "contraventamento em X opcional nas fachadas.",
           [Param("vaos_x", "Nº de vãos em X", "int", 2, 1, 30),
            Param("vao_x", "Vão em X", "float", 6.0, 0.1, 100, unidade="m"),
            Param("vaos_y", "Nº de vãos em Y", "int", 2, 1, 30),
            Param("vao_y", "Vão em Y", "float", 5.0, 0.1, 100, unidade="m"),
            Param("pavimentos", "Nº de pavimentos", "int", 3, 1, 100),
            Param("pe_direito", "Pé-direito", "float", 3.0, 0.1, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"), _perfil("viga", "Perfil das vigas", "W310X38.7"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento em X", "bool", False),
            _perfil("diagonal", "Perfil do contraventamento", "HSS101.6X6.4"),
            Param("q", "Sobrecarga nas vigas (LIVE)", "float", 8.0, 0, 1e4, unidade="kN/m")], predio),
    Modelo("galpao", "Galpão (duas águas)", "Pórticos de alma cheia com cobertura em duas águas, ligados por terças; "
           "contraventamento em X nas paredes e na cobertura dos vãos das pontas.",
           [Param("vao", "Vão", "float", 15.0, 1, 200, unidade="m"),
            Param("altura", "Altura dos pilares", "float", 6.0, 0.5, 50, unidade="m"),
            Param("flecha_cobertura", "Altura da cumeeira acima dos pilares", "float", 1.5, 0, 20, unidade="m"),
            Param("porticos", "Nº de pórticos", "int", 5, 2, 100),
            Param("espacamento", "Espaçamento entre pórticos", "float", 6.0, 0.5, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W310X38.7"), _perfil("viga", "Perfil das vigas", "W310X32.7"),
            _perfil("terca", "Perfil das terças", "C150X12.2"),
            Param("contraventamento", "Contraventamento (paredes e cobertura)", "bool", True),
            _perfil("diagonal", "Perfil do contraventamento", "HSS101.6X6.4"),
            Param("apoio", "Base dos pilares", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("norma", "Sobrecarga — casos das normas (marque um ou vários)", "multi", [list(NORMAS_TELHADO)[0]], opcoes=list(NORMAS_TELHADO)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 0.25, 0, 100, unidade="kN/m²")], galpao),
    Modelo("escada", "Escada", "Escada de um lance: longarinas inclinadas e degraus; nº de degraus pelo espelho "
           "máximo; topo apoiado na estrutura existente ou num patamar com pilares. Guarda-corpo e piso entram só como "
           "peso (DEAD).",
           [Param("altura", "Altura a vencer", "float", 3.0, 0.3, 30, unidade="m"),
            Param("projecao", "Projeção horizontal", "float", 4.2, 0.3, 50, unidade="m"),
            Param("largura", "Largura", "float", 0.9, 0.3, 5, unidade="m"),
            Param("espelho_max", "Espelho máximo", "float", 0.19, 0.10, 0.30, unidade="m"),
            _perfil("longarina", "Perfil das longarinas", "C200X17.1"),
            _perfil("degrau", "Perfil dos degraus", "C100X6.7"),
            Param("patamar", "Patamar no topo (0 = apoia na estrutura)", "float", 1.2, 0, 10, unidade="m"),
            _perfil("pilar", "Perfil dos pilares do patamar", "W150X22.5"),
            Param("apoio", "Base dos pilares do patamar", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("norma", "Sobrecarga — casos das normas (marque um ou vários)", "multi", [list(NORMAS_ESCADA)[1]], opcoes=list(NORMAS_ESCADA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 3.0, 0, 100, unidade="kN/m²"),
            Param("piso", "Peso dos degraus/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], escada),
    Modelo("plataforma", "Plataforma elevada", "Plataforma sobre pilares com vigas principais e secundárias; carga de "
           "área distribuída nas vigas pela largura de influência; guarda-corpo e piso só como peso (DEAD).",
           [Param("comprimento", "Comprimento (X)", "float", 6.0, 0.5, 200, unidade="m"),
            Param("largura", "Largura (Y)", "float", 4.0, 0.5, 200, unidade="m"),
            Param("vaos_x", "Nº de vãos de pilares em X", "int", 2, 1, 50),
            Param("vaos_y", "Nº de vãos de pilares em Y", "int", 1, 1, 50),
            Param("altura", "Altura do piso", "float", 3.0, 0.3, 50, unidade="m"),
            Param("espacamento", "Espaçamento máx. das secundárias", "float", 1.0, 0.2, 20, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W200X35.9"), _perfil("viga", "Perfil das vigas principais",
                                                                          "W250X32.7"),
            _perfil("secundaria", "Perfil das vigas secundárias", "W150X13"),
            Param("apoio", "Base dos pilares", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento em X (cantos)", "bool", True),
            _perfil("diagonal", "Perfil do contraventamento", "HSS73X4.8"),
            Param("norma", "Sobrecarga — casos das normas (marque um ou vários)", "multi", [list(NORMAS_PLATAFORMA)[0]], opcoes=list(NORMAS_PLATAFORMA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 5.0, 0, 200, unidade="kN/m²"),
            Param("piso", "Peso do piso/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], plataforma),
    Modelo("marinheiro", "Escada marinheiro", "Escada vertical: montantes de barra chata, degraus de barra redonda, "
           "suportes até a parede; carga concentrada da norma no degrau a meia altura; gaiola só como peso (DEAD).",
           [Param("altura", "Altura", "float", 6.0, 0.5, 30, unidade="m"),
            Param("largura", "Distância entre montantes", "float", 0.45, 0.3, 1.0, unidade="m"),
            Param("passo", "Espaçamento dos degraus", "float", 0.30, 0.2, 0.4, unidade="m"),
            Param("afastamento", "Afastamento da parede", "float", 0.20, 0.1, 1.0, unidade="m"),
            Param("suportes", "Espaçamento máx. dos suportes", "float", 2.0, 0.5, 10, unidade="m"),
            Param("chata_b", "Montante: largura da barra chata", "float", 64.0, 20, 200, unidade="mm"),
            Param("chata_t", "Montante: espessura", "float", 12.5, 3, 50, unidade="mm"),
            Param("redondo", "Degrau: Ø da barra redonda", "float", 22.0, 10, 50, unidade="mm"),
            _perfil("suporte", "Perfil dos suportes", "C100X6.7"),
            Param("base_no_piso", "Base apoiada no piso", "bool", True),
            Param("norma", "Sobrecarga — casos das normas (marque um ou vários)", "multi", [list(NORMAS_MARINHEIRO)[0]], opcoes=list(NORMAS_MARINHEIRO)),
            Param("P", "Carga manual (concentrada)", "float", 1.0, 0, 100, unidade="kN"),
            Param("gaiola", "Peso da gaiola (DEAD)", "float", 0.2, 0, 10, unidade="kN/m")], escada_marinheiro),
    Modelo("passarela", "Passarela", "Passarela de n vãos: vigas longitudinais e transversinas; apoiada na estrutura "
           "existente (altura 0) ou em pilares; sobrecarga da norma; guarda-corpo e piso só como peso (DEAD).",
           [Param("vaos", "Nº de vãos", "int", 1, 1, 50), Param("vao", "Vão", "float", 6.0, 0.5, 60, unidade="m"),
            Param("largura", "Largura", "float", 1.2, 0.4, 10, unidade="m"),
            Param("altura", "Altura dos pilares (0 = apoia na estrutura)", "float", 0.0, 0, 50, unidade="m"),
            Param("espacamento", "Espaçamento máx. das transversinas", "float", 1.0, 0.2, 10, unidade="m"),
            _perfil("viga", "Perfil das vigas longitudinais", "C200X17.1"),
            _perfil("transversina", "Perfil das transversinas", "C100X6.7"),
            _perfil("pilar", "Perfil dos pilares", "W150X22.5"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("norma", "Sobrecarga — casos das normas (marque um ou vários)", "multi", [list(NORMAS_PASSARELA)[0]], opcoes=list(NORMAS_PASSARELA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 2.0, 0, 100, unidade="kN/m²"),
            Param("piso", "Peso do piso/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], passarela),
    Modelo("piperack", "Pipe rack (ponte de tubulação)", "Pórticos transversais com níveis de tubulação e vigas "
           "longitudinais, contraventamento longitudinal no vão do meio; cargas mínimas de pré-dimensionamento da "
           "Petrobras N-2891 (operação PO_N-2891 e atrito PAH_N-2891) e combinações da Tabela 1.",
           [Param("porticos", "Nº de pórticos", "int", 5, 2, 100),
            Param("a", "Distância entre pórticos (a)", "float", 6.0, 1, 30, unidade="m"),
            Param("b", "Largura do pórtico (b)", "float", 6.0, 1, 30, unidade="m"),
            Param("niveis", "Nº de níveis de tubulação", "int", 2, 1, 10),
            Param("h1", "Elevação do 1º nível", "float", 5.0, 1, 50, unidade="m"),
            Param("dh", "Distância entre níveis", "float", 2.0, 0.5, 10, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"),
            _perfil("viga", "Perfil das vigas transversais", "W310X38.7"),
            _perfil("longitudinal", "Perfil das vigas longitudinais", "W200X26.6"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento longitudinal", "bool", True),
            _perfil("diagonal", "Perfil do contraventamento", "HSS101.6X6.4"),
            Param("categoria", "Categoria (N-2891 6.1.1.1)", "escolha", "II — 5 a 7,5 pol (pl = 3,0·a)",
                  opcoes=list(CATEGORIAS_N2891)),
            Param("ntubos", "Nº de tubos por nível (fs, Tabela 2)", "int", 8, 1, 200)], pipe_rack),
]
POR_CHAVE = {x.chave: x for x in MODELOS}


def gerar(chave: str, valores: dict | None = None):
    """ModeloSAP pronto (None = em branco)."""
    mod = POR_CHAVE[chave]
    if mod.gerar is None:
        return None
    return mod.gerar({**mod.padroes(), **(valores or {})})


def linhas_previa(m) -> list[tuple[np.ndarray, np.ndarray]]:
    """Pontas das barras (para o desenho de prévia do diálogo)."""
    return [(m.juntas[b["i"]], m.juntas[b["j"]]) for b in m.barras.values()]
