"""Peça grande (peça grande, 15/dez): o SOLIDWORKS próprio caía no meio da leitura e todos os perfis se perdiam. Agora a
leitura reabre o SOLIDWORKS e continua dos membros que faltam — testado com objetos falsos (sem SOLIDWORKS)."""
import pytest

from nucleo import sw_com as C


class Feat:
    def __init__(self, nome, prox=None, tipo="WeldMemberFeat"):
        self.Name, self._prox, self._tipo = nome, prox, tipo

    def GetTypeName2(self):
        return self._tipo

    def GetNextFeature(self):
        return self._prox


class Doc:
    def __init__(self, nomes):
        f = None
        for n in reversed(nomes):
            f = Feat(n, f)
        self.FirstFeature = Feat("Origem", f, "OriginProfileFeature")

    def GetPathName(self):
        return "peça grande.SLDPRT"

    def GetTitle(self):
        return "peça grande"


class Erro(Exception):
    pass


def _preparar(monkeypatch, quedas):
    """quedas = {nome do membro: quantas vezes derruba o SOLIDWORKS}."""
    abertos, fechados, lidos = [], [], []

    class SW:
        def CloseDoc(self, t):
            pass
    monkeypatch.setattr("nucleo.sw_proprio.conectar", lambda log: (abertos.append(1) or SW(), 100 + len(abertos), True))
    monkeypatch.setattr("nucleo.sw_proprio.fechar", lambda pid: fechados.append(pid))
    monkeypatch.setattr(C, "_pc", lambda: type("P", (), {"CoInitialize": staticmethod(lambda: None)}))
    monkeypatch.setattr(C, "abrir", lambda sw, arq: (Doc(["W250(1)", "W250(2)", "W250(3)", "Tubo(1)"]), True))
    monkeypatch.setattr(C, "_material", lambda o, c="": "ASTM A572")

    def membro(f, mat, P):
        if quedas.get(f.Name, 0) > 0:
            quedas[f.Name] -= 1
            raise Erro(-2147417851, "O servidor emitiu uma exceção.", None, None)
        lidos.append(f.Name)
        return {"recurso": f.Name, "perfil": "W 250 x 38,5", "segs": [[1]], "barras": [{"a": [0, 0, 0], "b": [1, 0, 0]}]}
    monkeypatch.setattr(C, "_membro", membro)
    monkeypatch.setattr("nucleo.sw_corpos.corpos_do_doc", lambda doc, log, nomes=None: [])
    return abertos, fechados, lidos


def test_solidworks_cai_e_a_leitura_continua(monkeypatch):
    abertos, fechados, lidos = _preparar(monkeypatch, {"W250(3)": 1})
    log = []
    d = C.ler_peca("peça grande.SLDPRT", log=log.append)
    assert [mb["recurso"] for mb in d["membros"]] == ["W250(1)", "W250(2)", "W250(3)", "Tubo(1)"]
    assert lidos == ["W250(1)", "W250(2)", "W250(3)", "Tubo(1)"]       # os já lidos não são relidos
    assert len(abertos) == 2 and fechados == [101, 102]                 # a instância própria é fechada nas duas
    assert any("parou lendo W250(3)" in t for t in log)


def test_cai_sempre_desiste_com_mensagem(monkeypatch):
    _preparar(monkeypatch, {"W250(2)": 9})
    with pytest.raises(RuntimeError, match="parou lendo W250\\(2\\)"):
        C.ler_peca("peça grande.SLDPRT", tentativas=2)


def test_erro_comum_de_um_membro_nao_reabre(monkeypatch):
    abertos, _, _ = _preparar(monkeypatch, {})
    monkeypatch.setattr(C, "_membro", lambda f, mat, P: (_ for _ in ()).throw(ValueError("sem esboço")) if f.Name == "W250(2)"
                        else {"recurso": f.Name, "perfil": "W", "segs": [], "barras": []})
    d = C.ler_peca("peça grande.SLDPRT")
    assert len(abertos) == 1 and d["membros"][1]["erro"] == "sem esboço"
