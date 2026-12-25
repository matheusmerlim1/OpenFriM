"""Usuários simulados — roteiro "galpão de treliça com pilares e chumbadores" (genérico, dimensões inventadas):
pórtico no plano XZ com dois pilares de 5 m, treliça plana de 1,2 m de altura no vão de 12 m, bases engastadas com
chumbador, peso próprio + carga distribuída no banzo superior, combinações da norma, análise, verificação e
relatório. Tudo pela interface; a ordem das etapas vem do perfil."""
from __future__ import annotations

from testes.usuarios.roteiro_comum import _aceitar, analise, relatorio, verificacao

VAO, PILAR, H_TRELICA = 12000.0, 5000.0, 1200.0
Q_KN_M = 2.5                                                  # kN/m = N/mm (o modelo fica em N, mm)


def geometria(u):
    u.etapa("geometria")
    u.comando("Esboço")
    u.item_lista("Planos", "Plano XZ")
    for k, v in enumerate((0, 0)):
        u.campo("Início u, v", v, idx=k)
    u.botao("▶")
    for du, dv in ((0, PILAR), (VAO, 0), (0, -PILAR)):
        u.campo("Δu, Δv", du, idx=0)
        u.campo("Δu, Δv", dv, idx=1)
        u.botao("↵")
    u.comando("Esboço")                                      # sai do esboço (mesmo botão)


def trelica(u):
    u.etapa("secoes")
    u.comando("Treliça")
    u.vista((VAO / 2, 0, PILAR), "linha de cima (banzo)")
    u.campo("Tubos na seção", 2)
    u.campo("Altura no início", H_TRELICA)
    u.campo("Comprimento do painel", 1500)
    u.ok()
    zs = [float(x[2]) for x in u.j.proj.sap.juntas.values()]
    if zs and abs(max(zs) - PILAR) > 1:                       # quem clica no banzo espera a treliça abaixo dele
        u.achado("surpresa", f"treliça: a linha clicada ({PILAR:.0f}) não virou o banzo superior — banzos em "
                             f"{min(z for z in zs if z > 1):.0f} e {max(zs):.0f} (altura centrada na linha?)")


def pilares(u):
    u.etapa("secoes")
    u.comando("Membro estrutural")
    u.vista((0, 0, PILAR / 2), "pilar esquerdo")
    u.vista((VAO, 0, PILAR / 2), "pilar direito")
    u.ok()


def apoios(u):
    u.etapa("apoios")
    u.comando("Fixação")
    for x in (0.0, VAO):
        u.vista((x, 0, 0), f"base do pilar x={x:.0f}")
    u.escolher("Tipo de apoio", "Engaste")
    u.marcar("Base em concreto")
    with u.dialogo(lambda d: u.ok(raiz=d), "Dados do chumbador"):
        u.botao("Dados do chumbador")
    u.ok()
    u.confere(len(u.j.proj.sap.restricoes) >= 2, "apoios: as duas bases não ficaram presas")


def cargas(u):
    u.etapa("cargas")
    u.comando("Padrões de carga")
    u.campo("Padrões de carga", "LIVE", tab=False)
    u.botao("Novo padrão")
    u.campo("Peso próprio", 0)
    u.escolher("Tipo (Design Type)", "Live")
    u.ok()
    with u.dialogo([_aceitar(u), _aceitar(u)], "Gravidade"):
        u.comando("Gravidade")
    u.comando("Cargas", "Distribuída na barra")
    for k in range(8):
        u.vista((750 + 1500 * k, 0, PILAR), f"banzo superior, barra {k + 1}")
    u.escolher("Padrão de carga", "LIVE")
    u.campo("Valor (início)", f"{Q_KN_M:g}".replace(".", ","))
    u.ok()
    conferir_cargas(u)


def conferir_cargas(u):
    """Tipo dos padrões (o NBR 8800 gera as combinações por ele) e onde a carga distribuída caiu."""
    m = u.j.proj.sap
    tipos = {k: (p.tipo or "").lower() for k, p in m.padroes.items()}
    u.confere(tipos.get("LIVE") == "live", f"cargas: o padrão LIVE ficou com tipo '{tipos.get('LIVE')}' "
                                           f"(escolhido: Live) — tipos: {tipos}")
    u.confere(all(t != "live" for k, t in tipos.items() if k != "LIVE"),
              f"cargas: outro padrão ficou com o tipo Live escolhido para o LIVE — tipos: {tipos}")
    barras = [c.barra for c in getattr(m.padroes.get("LIVE"), "barras", [])]
    topo = max(float(x[2]) for x in m.juntas.values())
    fora = [f for f in barras if min(float(m.juntas[m.barras[f][k]][2]) for k in "ij") < topo - 1]
    qs = sorted({round(t[2], 4) for c in getattr(m.padroes.get("LIVE"), "barras", []) for t in c.trechos})
    u.confere(qs == [Q_KN_M], f"cargas: digitado {Q_KN_M} kN/m, a distribuída ficou com {qs} kN/m")
    u.confere(barras and not fora, f"cargas: a distribuída caiu em {len(fora)} de {len(barras)} barra(s) fora do "
                                   f"banzo superior (z = {topo:.0f}): {fora[:8]}")


def combinacoes(u):
    u.etapa("combinacoes")
    u.comando("Norma e parâmetros")
    u.escolher("Norma de aço", "NBR 8800")
    u.botao("Gerar combinações da norma")
    u.ok()


ETAPAS = {"geometria": (geometria,), "secoes": (trelica, pilares), "apoios": (apoios,), "cargas": (cargas,),
          "combinacoes": (combinacoes,), "analise": (analise,), "verificacao": (verificacao,),
          "relatorio": (relatorio,)}


def rodar(u):
    for e in u.perfil.etapas:
        for fn in ETAPAS.get(e, ()):
            fn(u)
