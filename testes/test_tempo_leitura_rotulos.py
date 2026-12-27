"""Leitura do .$2k, rodada 8 de tempo (23/dez): nomes de nó/barra lidos como float testados sem a expressão regular
e lembrados pelo valor (_Rotulos), cargas nodais sem a lista por linha e o aviso de sistema por valor distinto,
barras de comprimento zero em lote — mesmos números e avisos (andaime grande: ler_sap 1,36 → 1,09 s, mesmo hash)."""
import re

import numpy as np
import pytest

from nucleo.sap.modelo_sap import _Rotulos
from testes.test_origem_sap import _sap


class _Antigo:
    """A versão de antes (só a expressão regular, texto a cada chamada)."""

    def __init__(self, nomes):
        self.mapa, self.nomes = {}, {}
        numericos = {}
        for n in nomes:
            s = str(n).strip()
            if re.fullmatch(r"-?\d+(\.0+)?", s) and int(float(s)) > 0:
                numericos[s] = int(float(s))
        prox = max(numericos.values(), default=0) + 1
        for n in nomes:
            s = str(n).strip()
            if s in self.mapa:
                continue
            if s in numericos:
                self.mapa[s] = numericos[s]
            else:
                self.mapa[s] = prox
                self.nomes[prox] = s[:-2] if s.endswith(".0") and s[:-2].lstrip("-").isdigit() and \
                    not s.startswith("-0") and len(s) < 18 else s   # 23/dez: junta "0.0" aparece como "0"
                prox += 1

    def __call__(self, n) -> int:
        s = str(n).strip()
        if s not in self.mapa:
            raise KeyError(s)
        return self.mapa[s]


NOMES = [1.0, 2.0, 12.0, 0.0, -0.0, -3.0, 1.5, 1e16, 1e300, float("inf"), float("nan"), "A", " B1 ", "7", "007",
         "-2", "3.00", 2.0, "x y", 1e-7, 123456789.0, "1.0"]


def test_rotulos_iguais_aos_de_antes():
    novo, velho = _Rotulos(NOMES), _Antigo(NOMES)
    assert novo.mapa == velho.mapa and novo.nomes == velho.nomes
    for n in NOMES + [12.0, -0.0, 0.0, 1.5, 1.5]:                # repetidos: do que ficou lembrado
        assert novo(n) == velho(n), n
    for n in (99.0, "Z", 4.0, 99.0):
        with pytest.raises(KeyError):
            novo(n)
    assert novo(-0.0) != novo(0.0)                               # ±0,0: textos diferentes, nºs diferentes
    assert novo.nomes[novo(0.0)] == "0" and novo.nomes[novo(-0.0)] == "-0.0"


def test_cargas_nodais_e_sistema_local(tmp_path):
    from nucleo.sap.leitura import ler_sap
    nos = {1: (0, 0, 0), 2: (0, 0, 3000), 3: (0, 0, 0)}
    t = _sap(nos, {1: (1, 2), 2: (3, 3)}).replace("END TABLE DATA", "\n".join([
        'TABLE:  "JOINT LOADS - FORCE"',
        "   Joint=2   LoadPat=DEAD   CoordSys=GLOBAL   F1=1,5   F3=-2000",
        "   Joint=2   LoadPat=DEAD   CoordSys=Local   F2=3   M1=4",
        "   Joint=1   LoadPat=DEAD   F1=7   M3=0,5",
        "   Joint=1   LoadPat=DEAD   CoordSys=Local   M2=1", "", "END TABLE DATA"]))
    arq = tmp_path / "m.$2k"
    arq.write_text(t, encoding="utf-8")
    m = ler_sap(arq)
    nos_lidos = m.padroes["DEAD"].nos
    assert [j for j, _ in nos_lidos] == [2, 2, 1, 1]
    assert np.array_equal(nos_lidos[0][1], [1.5, 0, -2000, 0, 0, 0])
    assert np.array_equal(nos_lidos[2][1], [7, 0, 0, 0, 0, 0.5])         # vírgula decimal
    assert [a for a in m.avisos if "lida como global" in a] == []     # Local sem eixos de nó = global (erros-25)
    assert any("comprimento zero" in a for a in m.avisos)
    assert any("nós coincidentes" in a for a in m.avisos)
