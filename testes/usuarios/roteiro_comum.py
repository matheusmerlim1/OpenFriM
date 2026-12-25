"""Usuários simulados — etapas comuns a todos os projetos: análise (F5 → escolher combinações → Analisar),
verificação pela norma e relatório (identificação obrigatória → Gerar). Dados de identificação genéricos."""
from __future__ import annotations

IDENTIFICACAO = (("Título do relatório", "Memória de cálculo — exemplo"), ("Autor", "Usuário de teste"),
                 ("Verificador", "Revisor de teste"), ("Aprovador", "Aprovador de teste"))


def _aceitar(u):
    return lambda d: u.ok(raiz=d)


def padroes_fora_das_combinacoes(m) -> list:
    """Padrões com carga que nenhuma combinação usa (ex.: combinações geradas antes de criar o padrão)."""
    usados = {c for cb in m.combos.values() for c, _ in cb.get("casos", [])}
    com_carga = [k for k, p in m.padroes.items() if p.peso_proprio or p.nos or p.barras or p.pontos or p.areas]
    return [k for k in com_carga if k not in usados]


def _avisados(u) -> set:
    """Padrões que o Verificar modelo aponta como fora de toda combinação (25/dez)."""
    from nucleo import verificar_modelo as VM
    return {k for x in VM.verificar(u.j.proj.sap, rigidez=False) if "fora de toda combinação" in x["texto"]
            for k in u.j.proj.sap.padroes if f" {k} " in x["texto"]}


def analise(u):
    u.etapa("analise")
    fora = padroes_fora_das_combinacoes(u.j.proj.sap)
    calados = [k for k in fora if k not in _avisados(u)]
    u.confere(not calados, f"análise: padrão(ões) com carga fora de toda combinação: {calados} — as combinações "
                           "foram geradas antes e não se atualizaram, e nada avisou")
    if fora:
        u.achado("surpresa", f"análise: Verificar modelo avisa padrão(ões) fora de toda combinação: {fora}")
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
