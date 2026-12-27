"""Erros-23 (textos dos avisos do solver interno).

1. O aviso de outro motor rodado no solver interno ("liberação de força axial, cortante ou torção") não citava a
   mola de rigidez parcial em P/V2/V3/T (erros-22), que também manda para o interno.
2. No aviso de mecanismo, "nó interno N" ficava em português no meio da frase en/es: a lista vinha separada por
   ", " e o tradutor não a parte nesse separador. Agora "; " (nucleo/mecanismos._lista)."""
import pytest

from nucleo.idioma import _ler


def test_aviso_do_motor_cita_a_mola():
    from nucleo.modelo import Barra, Ligacao, Modelo
    from nucleo.opensees_cisalhamento import motor_para
    mod = Modelo(barras=[Barra(1, 1, 2, 1, 1, lig_j=Ligacao(molas_ptv=((0, 5e4),)))])
    motor, av = motor_para(mod, "opensees")
    assert motor == "interno" and "mola de rigidez parcial" in av[0] and "P, V2, V3, T" in av[0]
    assert "partial fixity spring" in _ler("en").t(av[0])
    assert "resorte de rigidez parcial" in _ler("es").t(av[0])


@pytest.mark.parametrize("cod, palavra", [("en", "internal joint"), ("es", "nudo interno")])
def test_no_interno_traduzido_no_aviso_de_mecanismo(cod, palavra):
    from nucleo.mecanismos import aviso, aviso_empurrado
    nomes = {1: "3"}

    def nome(n):
        return nomes.get(n, f"nó interno {n}")
    t = _ler(cod).t
    textos = aviso([3, 43, 57], nome) + aviso_empurrado([43, 3], nome) + aviso(list(range(60, 120, 6)), nome)
    for a in textos:
        tr = t(a)
        assert "nó interno" not in tr and palavra in tr, tr
    assert "3 RX; nó interno 8 UZ" in textos[0]
    assert "(+2)" in textos[2]
