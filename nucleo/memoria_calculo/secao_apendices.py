"""Apêndices da memória (21/dez): aplicação de cada carregamento (saiu da seção CARREGAMENTOS, que fica só com a
lista) e identificação dos elementos em duas figuras (números pares numa, ímpares na outra)."""
from __future__ import annotations

from nucleo.memoria import br
from nucleo.memoria_calculo.blocos import MAX_LINHAS_LADO, lado_a_lado
from nucleo.carga_clique import comprimento
from nucleo.memoria_calculo.calculos import resultantes_padrao


def aplicacao_cargas(doc, m, figuras: dict, titulo: str) -> None:
    """Figura e cargas (nós e barras) de cada padrão com carga."""
    doc.titulo(titulo)
    for p, pad in m.padroes.items():
        R = resultantes_padrao(m, p)
        if not (pad.peso_proprio or pad.nos or pad.barras or pad.pontos):
            continue
        doc.titulo(p, 2)
        if pad.peso_proprio:
            from nucleo.idioma import t                 # pedaços traduzidos aqui: a frase montada não traduzia
            pp = br(pad.peso_proprio, 2)
            doc.par(t(f"Peso próprio dos perfis × {pp} (gerado pelo programa a partir da área e "
                      f"da massa específica): ") + (f"{br(-R[2], 2)} kN." if not (pad.nos or pad.barras)
                                                    else t("incluído na resultante abaixo.")))
        fz = [[j] + [br(v / 1e3, 2) for v in F[:3]] + [br(v / 1e6, 2) for v in F[3:]] for j, F in pad.nos]
        cab_f = ["Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)"]
        res_txt = f"Resultante: ΣFx = {br(R[0], 2)} kN; ΣFy = {br(R[1], 2)} kN; ΣFz = {br(R[2], 2)} kN."
        if pad.nos and not pad.barras and not pad.peso_proprio and len(fz) <= MAX_LINHAS_LADO:
            from nucleo.docx_tabela import ultimos
            ultimos(doc.d)[0].paragraph_format.keep_with_next = True         # título junto do caso
            lado_a_lado(doc, figuras.get(f"cargas:{p}"), f"Carregamento {p}", f"{p} — forças nos nós", cab_f, fz,
                        res_txt)
            continue
        if pad.nos:
            doc.tabela(f"{p} — forças nos nós", cab_f, fz)
        if pad.barras:
            doc.tabela(f"{p} — cargas distribuídas", ["Barra", "Direção", "Trecho (mm)", "q (kN/m)"],
                       [[c.barra, "(" + "; ".join(br(v, 2) for v in c.direcao) + ")",
                         f"{br(a, 0)} a {br(b_, 0)}",
                         br(qa, 2) if abs(qa - qb) < 1e-9 else f"{br(qa, 2)} a {br(qb, 2)}"]
                        for c in pad.barras for a, b_, qa, qb in c.trechos])
        doc.par(res_txt)
        doc.figura(figuras.get(f"cargas:{p}"), f"Carregamento {p}")


def identificacao(doc, m, figuras: dict, titulo: str) -> None:
    """Numeração dos nós e das barras em duas figuras (números pares numa, ímpares na outra) e a lista de barras."""
    from nucleo.figura_metades import metades, texto_metade
    doc.titulo(titulo)
    partes = [(figuras.get(f"numeracao_{k}"), mt) for k, mt in enumerate(metades(m), 1)]
    if partes and all(f for f, _ in partes):
        for f, mt in partes:
            doc.figura(f, f"Numeração dos nós e das barras — {texto_metade(mt)}")
    else:
        doc.figura(figuras.get("numeracao"), "Numeração dos nós e das barras")
    doc.tabela("Barras do modelo", ["Barra", "Nó I", "Nó J", "Seção", "L (mm)"],
               [[f, b["i"], b["j"], b["secao"], br(comprimento(m, f), 0)] for f, b in sorted(m.barras.items())],
               fonte=7)
