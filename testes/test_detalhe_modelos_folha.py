"""Modelos de folha do detalhamento: DXF de formato de folha como o que o SOLIDWORKS exporta (moldura, carimbo com
rótulos SCALE/SHEET/WEIGHT/…, propriedade $PRP e atributo) → campos editáveis reconhecidos, folha gerada com o modelo
(tabela fora do carimbo dele), JSON do OpenFriM ida e volta, .slddrt/.drwdot convertido pelo SOLIDWORKS próprio
(falso nos testes — nenhum SOLIDWORKS é aberto) e a interface (abrir, editar campo, desfazer, salvar, padrão)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

ezdxf = pytest.importorskip("ezdxf")

from nucleo.detalhe import estado as E, folha as FO, formatos as F, modelos_folha as MF  # noqa: E402
from nucleo.detalhe import primitivas as PR, sw_formato  # noqa: E402
from testes.detalhe_modelos import portico  # noqa: E402


def dxf_formato(arq, deslocar=(100.0, 50.0)):
    """Formato A3 no jeito do SOLIDWORKS: moldura, carimbo embaixo à direita com rótulos e propriedades."""
    dx, dy = deslocar
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    def ln(a, b, c, d):
        msp.add_line((a + dx, b + dy), (c + dx, d + dy))

    def tx(x, y, t, h=2.5):
        msp.add_text(t, height=h, dxfattribs={"insert": (x + dx, y + dy)})
    for a, b, c, d in ((0, 0, 420, 0), (420, 0, 420, 297), (420, 297, 0, 297), (0, 297, 0, 0),
                       (10, 10, 410, 10), (410, 10, 410, 287), (410, 287, 10, 287), (10, 287, 10, 10)):
        ln(a, b, c, d)
    for y in (18, 26, 34, 42, 50):
        ln(230, y, 410, y)
    ln(230, 10, 230, 58)
    ln(290, 10, 290, 50)
    ln(330, 10, 330, 50)
    tx(232, 44, "NAME")
    tx(292, 44, "DATE")
    tx(232, 36, "DRAWN")
    tx(232, 28, "CHECKED")
    tx(232, 20, "APPROVED")
    tx(332, 44, "SCALE :")
    tx(332, 36, "SHEET :")
    tx(332, 28, "WEIGHT :")
    tx(332, 20, "MATERIAL :")
    tx(232, 52, '$PRP:"Description"', 3.5)
    tx(332, 12, '$PRPSHEET:"DwgNo"')
    att = msp.add_attdef("REVISION", (395 + dx, 52 + dy), dxfattribs={"height": 2.5})
    att.dxf.text = ""
    tx(15, 280, "FORMATO DE TESTE")
    doc.saveas(arq)
    return arq


def test_campos_reconhecidos_do_dxf(tmp_path):
    mod = MF.importar_dxf(dxf_formato(tmp_path / "formato.dxf"))
    assert mod["formato"] == "A3" and mod["moldura"] == pytest.approx([10, 10, 400, 277])
    c = mod["campos"]
    for k in ("titulo", "desenho", "rev", "escala", "folha", "peso", "material", "desenhado", "desenhado_data",
              "verificado", "aprovado_data"):
        assert k in c, k
    assert c["titulo"][0] == pytest.approx(232) and c["escala"][0] > 332 + 5           # à direita de "SCALE :"
    assert c["desenhado"][0] == pytest.approx(232) and c["desenhado_data"][0] == pytest.approx(292)
    assert c["escala"][0] + c["escala"][2] <= 410 + 1e-6                               # até a linha da direita
    assert MF.campo_do_texto('$PRP:"Description"') == "titulo" and MF.campo_do_texto("Peso total") == "peso"
    car = MF.ret(mod["carimbo"])
    assert car.x <= 230 and car.y2 >= 50 and car.x2 == pytest.approx(420)
    textos = [t[3] for t in mod["textos"]]
    assert "SCALE :" in textos and not any("$PRP" in t for t in textos)


def test_folha_com_modelo_tabela_fora_do_carimbo_e_json(tmp_path):
    mod = MF.importar_dxf(dxf_formato(tmp_path / "formato.dxf"))
    m = portico()
    est = E.novo()
    est["modelos"] = {mod["nome"]: mod}
    est["folhas"] = [{"id": "f1", "tipo": "conjunto", "modelo": mod["nome"]}, {"id": "f2", "tipo": "vistas"}]
    est["carimbo"] = {"projeto": "X"}
    des = FO.gerar(m, est, pref={})
    fo = des.folhas[0]
    car = F.carimbo(fo.formato, fo.modelo)
    assert all(not b.ret.cruza(car) for b in fo.blocos) and fo.blocos
    gs = {g.id: g for g in PR.grupos(des, 0)}
    esc = gs["campo:escala"]
    assert esc.ancora == pytest.approx(tuple(mod["campos"]["escala"][:2]))
    assert any(p[0] == "t" and p[4] == fo.campos["escala"] for p in esc.prims)
    assert "campo:projeto" not in gs                                   # o modelo não tem o campo
    assert any(p[0] == "t" and p[4] == "FORMATO DE TESTE" for p in gs["moldura"].prims)
    assert des.folhas[1].modelo is None and "campo:projeto" in {g.id for g in PR.grupos(des, 1)}
    arq = MF.salvar(mod, tmp_path / "meu.json")
    assert MF.abrir(arq) == MF.normalizar(mod)
    (tmp_path / "x.json").write_text("{}")
    with pytest.raises(ValueError):                                    # JSON que não é modelo de folha
        MF.abrir(tmp_path / "x.json")
    m.detalhamento = est
    linhas = E.linhas_s2k(m)
    m2 = portico()
    E.ler_s2k(m2, linhas)
    assert m2.detalhamento["modelos"][mod["nome"]] == mod                # o modelo vai junto com o projeto


class _Doc:
    def __init__(self, fonte):
        self.fonte = fonte
        self.Extension = self

    def SaveAs(self, destino, *a):
        dxf_formato(destino)
        return True

    def GetTitle(self):
        return "Formato"


class _SW:
    def __init__(self):
        self.chamadas = []

    def NewDocument(self, arq, *a):
        self.chamadas.append(("NewDocument", arq))
        return _Doc(arq)

    def OpenDoc6(self, arq, *a):
        self.chamadas.append(("OpenDoc6", arq))
        return _Doc(arq)

    def CloseDoc(self, t):
        self.chamadas.append(("CloseDoc", t))


def test_slddrt_convertido_pelo_solidworks_proprio(tmp_path, monkeypatch):
    origem = tmp_path / "formato A3.slddrt"
    origem.write_bytes(b"x")
    sw = _SW()
    r = sw_formato.converter(origem, tmp_path / "f.dxf", sw=sw)
    assert r.exists() and sw.chamadas[0][0] == "OpenDoc6" and sw.chamadas[-1][0] == "CloseDoc"
    dot = tmp_path / "modelo.drwdot"
    dot.write_bytes(b"x")
    from nucleo import sw_proprio
    fechou = []
    monkeypatch.setattr(sw_proprio, "conectar", lambda log=None: (sw, 4242, True))
    monkeypatch.setattr(sw_proprio, "fechar", lambda pid: fechou.append(pid) or True)
    sw_formato.converter(dot, tmp_path / "g.dxf")
    assert sw.chamadas[-2][0] == "NewDocument" and fechou == [4242]       # instância própria aberta aqui: fecha
    with pytest.raises(ValueError):
        sw_formato.converter(tmp_path / "f.dxf", tmp_path / "h.dxf", sw=sw)
    from interface.detalhe import modelos_ui as MU
    mod = MU.ler(origem, sw=sw)
    assert mod["nome"] == "formato A3" and "escala" in mod["campos"]


pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from testes import test_detalhe_ui as _U  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def test_interface_abrir_editar_salvar_e_padrao(j, tmp_path):
    from interface.detalhe import modelos_ui as MU
    ed = _U._abrir(j, tmp_path)
    ed.pedir_texto = lambda *a: None
    assert MU.abrir(ed, str(dxf_formato(tmp_path / "formato.dxf"))) is not None
    fo = ed.des.folhas[0]
    assert fo.modelo and "formato" in ed.estado["modelos"] and ed.des.folhas[1].modelo is None
    assert f"{len(fo.modelo['campos'])} campo(s)" in ed.lb_status.text()
    ed.pedir_texto = lambda *a: "DESENHO-01"
    ed.duplo(ed.cena.itens["campo:desenho"])                           # duplo clique no campo do modelo
    assert ed.des.folhas[0].campos["desenho"] == "DESENHO-01"
    arq = MU.salvar(ed, str(tmp_path / "salvo.json"))
    assert MF.abrir(arq)["campos"] == ed.estado["modelos"]["formato"]["campos"]
    MU.aplicar(ed, None)
    assert ed.des.folhas[0].modelo is None and ed.estado["modelos"] == {}
    ed.desfazer()
    assert ed.des.folhas[0].modelo is not None
    assert MU.abrir(ed, str(tmp_path / "nao_existe.dxf")) is None and "Não foi possível" in ed.lb_status.text()
