"""Corpos do SOLIDWORKS que não são membros (15/dez): chapa (duas faces grandes paralelas) → plano + esboço + Chapa
na face que encosta nas vigas; outro corpo → peso no nó mais próximo. Malhas feitas aqui, como as do GetTessTriangles."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import modelador as MD
from nucleo import sw_corpos as SC


def _quad(a, b, c, d):
    return [[a, b, c], [a, c, d]]


def _prisma(anel, furo, z0, z1):
    """Malha fechada (triângulos, fora) de um prisma de base anel (n, 2) com um furo retangular (4, 2)."""
    tri = []
    A, F = np.asarray(anel, float), np.asarray(furo, float)
    for z, s in ((z0, -1), (z1, 1)):                 # tampas em 4 trapézios entre o anel e o furo (anel e furo 4 pts)
        for i in range(4):
            q = [np.r_[A[i], z], np.r_[A[(i + 1) % 4], z], np.r_[F[(i + 1) % 4], z], np.r_[F[i], z]]
            tri += _quad(*(q if s > 0 else q[::-1]))
    for L, s in ((A, 1), (F, -1)):                   # paredes de fora e do furo
        for i in range(4):
            a, b = L[i], L[(i + 1) % 4]
            q = [np.r_[a, z0], np.r_[b, z0], np.r_[b, z1], np.r_[a, z1]]
            tri += _quad(*(q if s > 0 else q[::-1]))
    return np.array(tri, float)


def _bloco(c, lado):
    x0, y0, z0 = np.asarray(c, float) - lado / 2
    a = [(0, 0), (lado, 0), (lado, lado), (0, lado)]
    A = [(x0 + x, y0 + y) for x, y in a]
    tri = []
    for z, s in ((z0, -1), (z0 + lado, 1)):
        q = [np.r_[p, z] for p in A]
        tri += _quad(*(q if s > 0 else q[::-1]))
    for i in range(4):
        a, b = A[i], A[(i + 1) % 4]
        tri += _quad(np.r_[a, z0], np.r_[b, z0], np.r_[b, z0 + lado], np.r_[a, z0 + lado])
    return np.array(tri, float)


ANEL = [(0, 0), (2000, 0), (2000, 1000), (0, 1000)]
FURO = [(800, 300), (1200, 300), (1200, 700), (800, 700)]


def test_classifica_chapa_com_furo_e_bloco():
    c = SC.classificar(_prisma(ANEL, FURO, 0.0, 9.5), "Placa1", "ASTM A36 Aço")
    assert c["tipo"] == "chapa" and c["espessura"] == pytest.approx(9.5)
    assert abs(c["normal"][2]) == pytest.approx(1.0) and len(c["anel"]) == 4 and len(c["furos"]) == 1
    assert c["area"] == pytest.approx(2000 * 1000 - 400 * 400)
    assert c["volume"] == pytest.approx((2000 * 1000 - 400 * 400) * 9.5)
    b = SC.classificar(_bloco((0, 0, 0), 200.0), "Olhal")
    assert b["tipo"] == "corpo" and b["volume"] == pytest.approx(200.0 ** 3)
    assert np.allclose(b["centro"], 0, atol=1e-6)
    tri = _prisma(ANEL, FURO, 0.0, 9.5)
    inv = tri[:, ::-1]                                                    # orientação trocada: mesma chapa
    assert SC.classificar(inv)["espessura"] == pytest.approx(9.5)


def test_chapa_vai_para_a_face_das_vigas_e_bloco_vira_peso():
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    c = [MD.adicionar_no(m, x, y, 100.0) for x, y in ANEL]               # vigas na cota 100
    for a, b in zip(c, c[1:] + c[:1]):
        MD.adicionar_barra(m, a, b, sec)
    corpos = [SC.classificar(_prisma(ANEL, FURO, 100.0, 112.0), "Chapa piso", "A36"),
              SC.classificar(_bloco((2000, 1000, 200), 100.0), "Bloco", "A36")]
    r = SC.aplicar_corpos(m, corpos)
    assert r["chapas"] == ["Chapa1"]
    ch = CH.lista(m.esboco)[0]
    assert ch["espessura"] == pytest.approx(12.0) and ch["direcao"] == "cego"
    P, _ = CH.malha_solido(m, ch)                                         # sólido entre 100 e 112, como no SW
    assert P[:, 2].min() == pytest.approx(100.0) and P[:, 2].max() == pytest.approx(112.0)
    a = next(iter(m.areas.values()))
    assert len(a.get("furos", [])) == 1
    assert all(abs(m.juntas[j][2] - 100.0) < 1e-6 for j in a["nos"])      # casca no plano das vigas
    (nome, P_n, jn), = r["pesos"]
    assert nome == "Bloco" and jn == c[2]                                 # nó mais perto (2000, 1000)
    assert P_n == pytest.approx(m.materiais["A36"]["gama"] * 100.0 ** 3)
    assert any(j == c[2] and F[2] == pytest.approx(-P_n) for j, F in m.padroes["DEAD"].nos)


def test_leitor_sw_aplica_os_corpos_junto_com_os_membros():
    from nucleo import leitor_sw
    m = MD.novo_modelo()
    MD.adicionar_no(m, 0.0, 0.0, 0.0)
    c = SC.classificar(_prisma(ANEL, FURO, 0.0, 8.0), "Chapa", "")
    dados = {"arquivo": "x.SLDPRT", "material": "", "membros": [],
             "corpos": [{k: (v.tolist() if isinstance(v, np.ndarray) else [x.tolist() for x in v] if k == "furos"
                             else v) for k, v in c.items()}]}                # como vem do COM (listas)
    r = leitor_sw.aplicar(m, dados)
    assert r["chapas"] == ["Chapa1"] and CH.lista(m.esboco)[0]["espessura"] == pytest.approx(8.0)
    assert any("A36" in a for a in r["avisos"])                          # sem material na peça → A36, com aviso
