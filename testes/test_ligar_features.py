"""Ligar a feature às outras peças (opção "lig_ext", 17/dez): torre e plataforma/mão francesa feitas com ferramentas
separadas se prendem com abraçadeiras onde os tubos se cruzam; sem a opção ficam soltas (como antes); refazer
qualquer uma das duas mantém a ligação."""
import numpy as np

from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import trelica3d as T3
from nucleo.modelador import novo_modelo


def _ret(e, x0, y0, x1, y1, z):
    P = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return [S.nova_linha(e, P[k], P[(k + 1) % 4])["id"] for k in range(4)]


def _torre_e_braco(lig: str):
    """Torre 900 × 700 × 3 m e mão francesa de 1,8 m em balanço cuja viga passa ao lado dos montantes da torre."""
    m = novo_modelo()
    e = S.esboco_do_modelo(m)
    torre = T3.nova(m, "andaime", _ret(e, 0, 0, 900, 700, 0), altura=3000, nivel=1000, vao_c=1000, vao_l=1000)
    ln = S.nova_linha(e, (450, 800, 2300), (450, -1800, 2300))["id"]
    braco = T3.nova(m, "mao", [ln], afastados=True, mf_qtd=2, mf_dist=996.6, mf_repetir="centro", mf_altura=600,
                    mf_inclinada="baixo", mf_inc_ini=900.0, mf_ponto=2400, mf_ligacao="nenhum", lig_ext=lig)
    return m, torre, braco


def _ext(m, t, outra):
    """Abraçadeiras da feature t com um nó num tubo da outra feature."""
    nos = {m.barras[f][q] for f in outra["barras"] if f in m.barras for q in "ij"}
    return [f for f in t["barras"] if f in m.barras and LT.eh_ligacao(m, f) and
            (m.barras[f]["i"] in nos or m.barras[f]["j"] in nos)]


def test_sem_opcao_fica_solto():
    m, torre, braco = _torre_e_braco("nao")
    assert not _ext(m, braco, torre)
    assert LT.grupos_soltos(m)                                  # a mão francesa é outra parte


def test_com_opcao_liga_e_sobrevive_a_refazer():
    m, torre, braco = _torre_e_braco("sim")
    n = len(_ext(m, braco, torre))
    assert n >= 2 and not LT.grupos_soltos(m)
    for f in _ext(m, braco, torre):                             # barra curta, ~ (D1 + D2)/2
        a, b = (np.asarray(m.juntas[m.barras[f][q]], float) for q in "ij")
        assert 1.0 < np.linalg.norm(b - a) <= 1.25 * 48.3 * 2
    T3.editar(m, torre["nome"], nivel=750)                      # refaz a torre: a ligação continua
    assert not LT.grupos_soltos(m)
    T3.editar(m, braco["nome"], mf_qtd=2)                       # refaz o braço: liga de novo (a torre mudou)
    n2 = len(_ext(m, braco, torre))
    assert n2 >= n and not LT.grupos_soltos(m)
    T3.editar(m, braco["nome"], mf_qtd=2)                       # refazer de novo não duplica
    assert len(_ext(m, braco, torre)) == n2


def test_liga_tubo_solto():
    """Tubo desenhado à mão (fora de feature) cruzando a torre também liga."""
    from nucleo.andaime import secao_tubo
    from nucleo.modelador import importar_linhas
    m = novo_modelo()
    e = S.esboco_do_modelo(m)
    importar_linhas(m, [((-500, -48.3, 1500), (1500, -48.3, 1500))], secao_tubo(m))
    T3.nova(m, "andaime", _ret(e, 0, 0, 1000, 800, 0), altura=2000, nivel=1000, vao_c=1000, vao_l=1000,
            lig_ext="sim")
    assert not LT.grupos_soltos(m)
