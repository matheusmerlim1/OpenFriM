"""Face da casca nos resultados (15/dez): pior das faces, superior (topo), inferior (fundo) ou meio (só membrana),
como o seletor Top/Bottom do SOLIDWORKS Simulation."""
import numpy as np

from nucleo import areas as AR
from nucleo import modelador as MD

E, NU, T = 200000.0, 0.3, 10.0
XYZ = np.array([[0, 0, 0], [100, 0, 0], [100, 100, 0], [0, 100, 0]], float)


def test_membrana_pura_e_igual_nas_tres_faces():
    d = np.zeros((4, 6))
    d[:, 0] = XYZ[:, 0] * 1e-4                                 # alongamento uniforme em x
    s = AR.tensoes(XYZ, d, E, NU, T, "casca")
    assert s["vm_meio"] > 0
    assert abs(s["vm_topo"] - s["vm_meio"]) < 1e-6 and abs(s["vm_fundo"] - s["vm_meio"]) < 1e-6
    assert abs(s["normal_meio"] - s["normal_topo"]) < 1e-6


def test_flexao_pura_zera_o_meio_e_troca_sinal_entre_faces():
    d = np.zeros((4, 6))
    d[:, 2] = (XYZ[:, 0] ** 2) * 1e-5                          # curvatura em x (w = k x²/2)
    d[:, 4] = -2 * XYZ[:, 0] * 1e-5                            # θy = −∂w/∂x
    s = AR.tensoes(XYZ, d, E, NU, T, "casca")
    assert s["vm_meio"] < 1e-9 * max(s["vm_topo"], 1)
    assert s["vm_topo"] > 0 and abs(s["vm_topo"] - s["vm_fundo"]) < 1e-6 * s["vm_topo"]
    assert s["vm"] == max(s["vm_topo"], s["vm_fundo"])


def test_seletor_de_face_muda_o_valor_mostrado(j):
    j.novo("plataforma")
    m = j.proj.sap
    MD.definir_secao_area(m, "CH8", "casca", "A36", 8.0)
    for c in MD.paineis_fechados(m):
        MD.adicionar_area(m, c, "CH8")
    j.editor.recarregar()
    j._modelo_mudou()
    rod, = analisar(j, [next(iter(m.combos))])
    cas = j.proj.cascas(rod.combo, rod)
    og = j.grafico
    esperado = {"Pior das faces": "vm", "Superior (topo)": "vm_topo", "Inferior (fundo)": "vm_fundo",
                "Meio (membrana)": "vm_meio"}
    assert [j.cb_face.itemText(k) for k in range(j.cb_face.count())] == list(esperado)
    for txt, chave in esperado.items():
        j.cb_face.setCurrentText(txt)
        sv = j._valores_casca("Tensão de von Mises", cas, rod, -1)
        assert np.allclose(sv, og.converter(cas[chave], "tensao"))
        cab = j._desenhar(j.vista, "Tensão de von Mises", rod.combo, rod, -1)
        assert txt.split(" (")[0].lower() in cab.lower()                    # o cabeçalho diz a face
    assert cas["vm_meio"].max() < cas["vm"].max()                          # laje fletida: meio menor que as faces
    j.cb_face.setCurrentText("Inferior (fundo)")
    assert j.cfg.value("vista/face_casca") == "Inferior (fundo)"           # lembra a escolha


from testes.test_simulacoes import analisar, app, j  # noqa: F401,E402
