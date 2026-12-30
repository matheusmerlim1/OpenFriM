"""Registro das cenas do balão animado (interface.dica_cena): chave do ícone → (linha do tempo, desenho).
Têm prioridade sobre os roteiros simples (interface.dica_roteiro) e sobre a animação genérica.

Ícones repetidos em botões diferentes (ex.: a abraçadeira em Cargas EN 12811-1, Verificar e Analisar abraçadeiras)
ganham a cena pelo NOME do botão (POR_NOME)."""
from __future__ import annotations

from interface import dica_cena_abrac as B
from interface import dica_cena_andaime as A
from interface import dica_cena_gc as G
from interface import dica_cena_mao as M
from interface import dica_cena_modelo as D
from interface import dica_cena_otim as O
from interface import dica_cena_res as R
from interface import dica_cena_tubos as T
from interface.dica_cena import estado
from interface.dica_quadro import Quadro


def _especificas():
    from interface import (dica_cena_cargas_pre, dica_cena_concreto, dica_cena_ribbon_analise, dica_cena_ribbon_perfil,
                           dica_cena_ribbon_res, dica_cena_sapata)
    return (dica_cena_ribbon_perfil, dica_cena_concreto, dica_cena_sapata, dica_cena_cargas_pre,
            dica_cena_ribbon_analise, dica_cena_ribbon_res)


CENAS: dict = {
    "mao": (M.MAO, M.mao),
    "pega_viga": (M.PEGA_VIGA, M.pega_viga),
    "andaime": (A.ANDAIME, A.andaime),
    "torre": (A.TORRE, A.torre),
    "plataforma": (A.PLATAFORMA, A.plataforma),
    "guarda_corpo": (G.GUARDA_CORPO, G.guarda_corpo),
    "trelica": (A.TRELICA, A.trelica),
    "contrav": (A.CONTRAV, A.contrav),
    "tubo": (T.TUBO, T.tubo),
    "tubo_andaime": (T.TUBO_ANDAIME, T.tubo_andaime),
    "remover_tubo": (T.REMOVER, T.remover_tubo),
    "incluir_tubo": (T.INCLUIR, T.incluir_tubo),
    "cabo": (T.CABO, T.cabo),
    "ligar_tubos": (T.LIGAR, T.ligar_tubos),
    "verificar_abrac": (T.VERIFICAR, T.verificar_abrac),
    "analisar_abrac": (B.ANALISAR, B.analisar_abrac),
    "detalhes_verif": (B.DETALHES, B.detalhes_verif),
    "cargas_en": (B.CARGAS_EN, B.cargas_en),
    "verificar_norma": (R.VERIFICAR_NORMA, R.verificar_norma),
    "comparar": (R.COMPARAR, R.comparar),
    "filtro": (R.FILTRO, R.filtro),
    "sem_resultado": (R.SEM_RESULTADO, R.sem_resultado),
    "dividir_tela": (R.DIVIDIR_TELA, R.dividir_tela),
    "material": (R.MATERIAL, R.material),
    "membro": (D.MEMBRO, D.membro),
    "combinacao": (D.COMBINACAO, D.combinacao),
    "recarregar": (D.RECARREGAR, D.recarregar),
    "cargas": (D.CARGAS, D.cargas),
    "otimizada": (O.OTIMIZADA, O.otimizada),
    "salvar_como": (O.SALVAR, O.salvar_como),
}
for _m in _especificas():                          # cenas específicas dos botões que caíam na genérica (23/dez)
    CENAS.update(_m.CENAS)
POR_NOME: dict = {"Verificar abraçadeiras": "verificar_abrac", "Analisar abraçadeiras": "analisar_abrac",
                  "Cargas EN 12811-1": "cargas_en", "Verificar norma": "verificar_norma",
                  "Ligar tubos do andaime nas abraçadeiras": "ligar_tubos",
                  "Dividir a tela": "dividir_tela", "Cargas": "cargas",
                  # 23/dez: ícones repetidos (tabela, norma, diagnóstico, distribuída) — cada botão com a sua cena
                  "Conferir entradas": "conferir_entradas", "Diagnóstico": "diagnostico", "Ver todas as cargas":
                  "ver_cargas", "Norma e parâmetros": "norma_param", "Nós": "tabela_nos", "Exibição": "exibicao",
                  "Tabelas": "tabelas_res", "Como o programa calcula": "como_calcula",
                  "Cargas pré-estabelecidas": "cargas_pre", "Seções": "secoes",
                  # 29/dez: os 2 botões do modo Cascas repetiam Resultados: perfis e Chapa
                  "Ver malha": "ver_malha", "Configurar cascas…": "cfg_casca"}


def _referencias():
    from interface.dica_cena_ribbon_res import cenas_referencia
    ref = cenas_referencia()
    CENAS.update(ref)
    POR_NOME.update({k.split(":", 1)[1]: k for k in ref})        # aba 8 Referência: uma cena por norma


_referencias()


def _detalhamento():
    from interface import dica_cena_detalhe as DT                # aba 9 Detalhamento (28/dez)
    CENAS.update(DT.CENAS)
    POR_NOME.update(DT.POR_NOME)


_detalhamento()


def tem_cena(chave) -> bool:
    return bool(chave) and chave in CENAS


def desenhar(p, largura: int, altura: int, chave: str, t: float) -> Quadro:
    """Quadro da cena ``chave`` no instante t (s, em laço): fundo, desenho, cursor e borda. Devolve o Quadro (o que
    foi desenhado: contagem e textos — para os testes)."""
    from interface.dica_desenho import cursor
    cena, func = CENAS[chave]
    e = estado(cena, t)
    q = Quadro(p, largura, altura, e)
    q.fundo()
    func(q)
    if cena.cursor:
        cursor(p, q.px(*e.cur), e.clicando)
    q.borda()
    return q
