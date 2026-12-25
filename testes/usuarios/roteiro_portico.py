"""Usuários simulados — roteiro "pórtico simples" (genérico, dimensões inventadas): dois pilares de 4 m e uma viga de
6 m no plano XZ, desenhados no esboço e transformados em membros de uma vez, bases engastadas, peso próprio + carga
distribuída na viga, combinações da norma, análise, verificação e relatório. Tudo pela interface."""
from __future__ import annotations

from testes.usuarios.roteiro_comum import _aceitar, analise, relatorio, verificacao
from testes.usuarios.roteiro_galpao import combinacoes

VAO, PILAR, Q_KN_M = 6000.0, 4000.0, 5.0


def geometria(u):
    u.etapa("geometria")
    u.comando("Esboço")
    u.item_lista("Planos", "Plano XZ")
    for k in range(2):
        u.campo("Início u, v", 0, idx=k)
    u.botao("▶")
    for du, dv in ((0, PILAR), (VAO, 0), (0, -PILAR)):
        u.campo("Δu, Δv", du, idx=0)
        u.campo("Δu, Δv", dv, idx=1)
        u.botao("↵")
    u.comando("Esboço")


def membros(u):
    u.etapa("secoes")
    u.comando("Membro estrutural")
    for p, nome in (((0, 0, PILAR / 2), "pilar esquerdo"), ((VAO / 2, 0, PILAR), "viga"),
                    ((VAO, 0, PILAR / 2), "pilar direito")):
        u.vista(p, nome)
    u.ok()
    u.confere(len(u.j.proj.sap.barras) == 3, f"membros: {len(u.j.proj.sap.barras)} barra(s) em vez de 3")


def apoios(u):
    u.etapa("apoios")
    u.comando("Fixação")
    for x in (0.0, VAO):
        u.vista((x, 0, 0), f"base x={x:.0f}")
    u.escolher("Tipo de apoio", "Engaste")
    u.ok()
    u.confere(len(u.j.proj.sap.restricoes) == 2, "apoios: as duas bases não ficaram presas")


def cargas(u):
    u.etapa("cargas")
    with u.dialogo([_aceitar(u), _aceitar(u)], "Gravidade"):
        u.comando("Gravidade")
    u.comando("Padrões de carga")
    u.campo("Padrões de carga", "LIVE", tab=False)
    u.botao("Novo padrão")
    u.escolher("Tipo (Design Type)", "Live")
    u.ok()
    u.comando("Cargas", "Distribuída na barra")
    u.vista((VAO / 2, 0, PILAR), "viga")
    u.escolher("Padrão de carga", "LIVE")
    u.campo("Valor (início)", f"{Q_KN_M:g}".replace(".", ","))
    u.ok()
    m = u.j.proj.sap
    live = m.padroes.get("LIVE")
    qs = sorted({round(t[2], 4) for c in getattr(live, "barras", []) for t in c.trechos})
    u.confere(qs == [Q_KN_M], f"cargas: digitado {Q_KN_M} kN/m na viga, ficou {qs}")
    u.confere((getattr(live, "tipo", "") or "").lower() == "live",
              f"cargas: tipo do LIVE = '{getattr(live, 'tipo', None)}' (escolhido: Live)")


ETAPAS = {"geometria": (geometria,), "secoes": (membros,), "apoios": (apoios,), "cargas": (cargas,),
          "combinacoes": (combinacoes,), "analise": (analise,), "verificacao": (verificacao,),
          "relatorio": (relatorio,)}


def rodar(u):
    for e in u.perfil.etapas:
        for fn in ETAPAS.get(e, ()):
            fn(u)
