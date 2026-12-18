"""Linhas das tabelas grandes do .$2k sem o caminho geral de exportar_sap._linha (18/dez): as 100 mil cargas nodais do
modelo grande. O MESMO texto de _linha(Joint=…, LoadPat=…, CoordSys="GLOBAL", F1=…, …, M3=…) — os campos de
texto passam pelo mesmo _v; os números (float) saem com f"{x:.10g}", como em _v (testes/test_tempo_arquivo_s2k.py
compara as duas formas)."""
from __future__ import annotations

_GDL = ("F1", "F2", "F3", "M1", "M2", "M3")


def linhas_cargas_nos(m, J) -> list[str]:
    """JOINT LOADS - FORCE: uma linha por carga nodal de cada padrão (na ordem dos padrões e das cargas)."""
    from nucleo.edicao.exportar_sap import _v
    out = []
    nomes: dict = {}
    for p in m.padroes.values():
        pre = f"   LoadPat={_v(p.nome)}   CoordSys=GLOBAL"
        for j, F_ in p.nos:
            nj = nomes.get(j)
            if nj is None:
                nj = nomes[j] = f"   Joint={_v(J(j))}"
            vs = [float(x) for x in F_]
            if len(vs) != 6:                     # (zip de _linha para nos 6 nomes: corta o que sobra)
                vs = vs[:6]
            out.append(nj + pre + "".join(f"   {k}={x:.10g}" for k, x in zip(_GDL, vs)))
    return out
