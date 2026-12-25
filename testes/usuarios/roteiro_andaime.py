"""Usuários simulados — roteiro "andaime tubular com abraçadeiras e plataforma" (genérico, dimensões inventadas):
retângulo de 2,5 m × 1,2 m no plano XY → Andaime (tubo Ø48,3 × 3,2) com 4 m de altura → Plataforma no nível de
trabalho → cargas da EN 12811-1 → análise → verificação das abraçadeiras e das barras → relatório."""
from __future__ import annotations

from testes.usuarios.roteiro_comum import analise, relatorio, verificacao

C, L, H = 2500.0, 1200.0, 4000.0


def geometria(u):
    u.etapa("geometria")
    u.comando("Esboço")
    u.item_lista("Planos", "Plano XY")
    for k in range(2):
        u.campo("Início u, v", 0, idx=k)
    u.botao("▶")
    for du, dv in ((C, 0), (0, L), (-C, 0), (0, -L)):
        u.campo("Δu, Δv", du, idx=0)
        u.campo("Δu, Δv", dv, idx=1)
        u.botao("↵")
    u.comando("Esboço")


def andaime(u):
    u.etapa("secoes")
    u.comando("Andaime")
    u.vista((C / 2, 0, 0), "lado de 2,5 m do retângulo")
    u.campo("Altura", H)
    u.campo("Altura de cada nível", 2000)
    u.ok()
    from nucleo import esboco as S
    ts = S.esboco_do_modelo(u.j.proj.sap).get("trelicas", [])
    u.confere(any(t.get("tipo") == "andaime" for t in ts), "andaime: não foi criado")


def cargas(u):
    u.etapa("cargas")
    with u.dialogo(lambda d: u.ok(raiz=d), "Cargas EN 12811-1"):
        u.comando("Cargas EN 12811-1")


def abracadeiras(u):
    u.etapa("verificacao")
    with u.dialogo(lambda d: u.ok(raiz=d), "Analisar abraçadeiras"):
        u.comando("Analisar abraçadeiras")
    u.esperar("abraçadeiras")
    u.confere(bool(getattr(u.j, "abrac_res", None)), "abraçadeiras: sem resultado")


ETAPAS = {"geometria": (geometria,), "secoes": (andaime,), "cargas": (cargas,), "analise": (analise,),
          "verificacao": (verificacao, abracadeiras),
          "relatorio": (relatorio,)}


def rodar(u):
    for e in u.perfil.etapas:
        for fn in ETAPAS.get(e, ()):
            fn(u)
