"""Usuários simulados — etapas comuns a todos os projetos: análise (F5 → escolher combinações → Analisar),
verificação pela norma e relatório (identificação obrigatória → Gerar). Dados de identificação genéricos."""
from __future__ import annotations

IDENTIFICACAO = (("Título do relatório", "Memória de cálculo — exemplo"), ("Autor", "Usuário de teste"),
                 ("Verificador", "Revisor de teste"), ("Aprovador", "Aprovador de teste"))


def _aceitar(u):
    return lambda d: u.ok(raiz=d)


def analise(u):
    u.etapa("analise")
    u.comando("Verificar modelo")

    def escolher_combos(d):
        u.botao("Marcar todas", raiz=d)
        u.ok(raiz=d)
    with u.dialogo(escolher_combos, "Analisar"):
        u.comando("Analisar")
    u.esperar("análise")
    u.confere(bool(u.j.combos_rodados()), "análise: nenhuma combinação rodou")


def verificacao(u):
    u.etapa("verificacao")
    with u.dialogo(_aceitar(u), "Verificar norma"):
        u.comando("Verificar norma")
    u.esperar("verificação")
    u.confere(bool(getattr(u.j, "aisc", None)), "verificação: nenhuma barra verificada")
    u.comando("Razão (norma)")


def relatorio(u):
    u.etapa("relatorio")

    def preencher(d):
        for rot, val in IDENTIFICACAO:
            u.campo(rot, val, raiz=d)
        u.ok(raiz=d)
    with u.dialogo(preencher, "Relatório"):
        u.comando("Relatório")
    u.esperar("relatório", 300)
    pasta = u.j.proj.pasta_trabalho / "relatorio"
    u.confere(pasta.exists() and any(pasta.rglob("*.docx")), "relatório: nenhum .docx gerado")
