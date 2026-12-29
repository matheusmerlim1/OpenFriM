"""Regressão (erros-46) contra o SAP2000 26 (testes/bateria_sap_erros46, valores em erros46_sap.json): recalque de
apoio num sistema de coordenadas nomeado (antes lido como global, com aviso: reações até 17 % fora) e as
deformações impostas de barra além da axial (FRAME LOADS - STRAIN)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros46 as B

SAP = json.loads((Path(__file__).with_name("erros46_sap.json")).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    return B.resultados_of(tmp_path_factory.mktemp("e46"), SAP["tabelas"])


def _nome(k: str) -> str:
    c, n = k.split("|")
    return f"{c}|{n[:-2] if n.endswith('.0') else n}"


def _confere(of, combo: str, tol: float = 2e-3, sap: dict | None = None):
    sap = sap or SAP
    for grupo in ("reacoes", "desloc"):
        for k, s in sap[grupo].items():
            if not k.startswith(combo + "|") or "~" in k:           # nó interno do SAP2000 (malha)
                continue
            o = of[grupo][_nome(k)]
            esc = max(1e-6, max(abs(x) for x in s))
            assert max(abs(a - b) for a, b in zip(s, o)) <= tol * esc + 1e-9, (grupo, k, s, o)
    for k, (si, sj) in sap["pontas"].items():
        if k.startswith(combo + "|") and "~" not in k:
            oi, oj = of["pontas"][_nome(k)]
            for s, o in ((si, oi), (sj, oj)):
                esc = max(1e-6, max(abs(x) for x in s))
                assert max(abs(a - b) for a, b in zip(s, o)) <= tol * esc + 1e-9, (k, s, o)


def test_recalque_em_sistema_nomeado(of):
    assert not any("lido como global" in a for a in of["avisos"])
    _confere(of, "CREC")


def _so(nos: set, barras: set) -> dict:
    """SAP só com os nós/barras escolhidos (as outras deformações impostas — Strain12/13, Curvature1 — seguem fora)."""
    return {g: {k: v for k, v in SAP[g].items() if k.split("|")[1].split(".")[0] in (barras if g == "pontas" else nos)}
            for g in ("reacoes", "desloc", "pontas")}


def test_curvaturas_2_e_3(of):
    """Curvature2/Curvature3 (antes ignoradas com aviso): barras 6 e 7 (nós 11–14)."""
    assert not any("Curvature2" in a or "Curvature3" in a for a in of["avisos"])
    assert any("Curvature1" in a for a in of["avisos"])
    sap = _so({"11", "12", "13", "14"}, {"6", "7"})
    assert abs(sap["reacoes"]["CS|13"][4]) > 10 and len(sap["pontas"]) == 4
    _confere(of, "CS", sap=sap)


def test_curvaturas_gravadas_e_reabertas(tmp_path):
    """Salvo pelo programa (como gradiente de temperatura) e reaberto: as mesmas curvaturas."""
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m1 = ler_sap(B.s2k(tmp_path, SAP["tabelas"]))
    m2 = ler_sap(escrever_s2k(m1, tmp_path / "b.$2k"))
    c1, c2 = sorted(m1.padroes["S"].curvaturas), sorted(m2.padroes["S"].curvaturas)
    assert len(c1) == 2 and len(c2) == 2
    for a, b in zip(c1, c2):
        assert a[0] == b[0] and all(abs(x - y) <= 1e-9 * max(abs(x), 1e-12) for x, y in zip(a[1:], b[1:]))
