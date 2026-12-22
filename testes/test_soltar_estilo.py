"""Clique no nó com o painel de Fixação/Cargas ou Içamento aberto (22/dez: "estou tentando fixar essa estrutura mas
não está funcionando"): o estilo de câmera do VTK pega o foco ao apertar e o soltar não chegava à janela — agora o fim
da interação do estilo faz as vezes do soltar. Na janela real (com interator) o clique foi conferido por script."""
from interface.janela.soltar_estilo import ouvir_soltar
from testes.test_clique_rotulo_selecao import _modelo
from testes.test_chapas import app, j  # noqa: F401


class _Estilo:
    def __init__(self):
        self.obs, self.n = {}, 0

    def AddObserver(self, ev, f):
        self.n += 1
        self.obs[self.n] = (ev, f)
        return self.n

    def RemoveObserver(self, tag):
        self.obs.pop(tag, None)

    def fim(self):                                           # o estilo terminou a interação (soltou o botão)
        for _ev, f in list(self.obs.values()):
            f(self, "EndInteractionEvent")


class _It:
    def __init__(self, x, y, estilo):
        self.pos, self.estilo = (x, y), estilo

    def GetInteractorStyle(self):
        return self.estilo

    def GetEventPosition(self):
        return self.pos

    def GetControlKey(self):
        return 0

    def GetCommand(self, _tag):
        return type("C", (), {"SetAbortFlag": lambda *_: None})()


def test_ouvir_soltar_uma_vez_so():
    class J:
        pass
    st, vistos = _Estilo(), []
    it = _It(5, 7, st)
    assert ouvir_soltar(J, it, lambda x, y: vistos.append((x, y)))
    assert ouvir_soltar(J, it, lambda x, y: vistos.append(("2", x, y)))   # o novo substitui o pendente
    st.fim()
    st.fim()
    assert vistos == [("2", 5, 7)] and not st.obs
    assert not ouvir_soltar(J, _It(0, 0, None), lambda x, y: None)


def test_clique_na_fixacao_seleciona_pelo_fim_da_interacao(j, monkeypatch):  # noqa: F811
    m = _modelo(j, monkeypatch)
    no = next(iter(m.juntas))
    j.abrir_carga_clique("apoio")
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: no if alvo == "nos" else None)
    st = _Estilo()
    j._clique_tela(_It(100, 100, st), None)                  # apertou: o estilo pega o foco, o soltar não chega
    assert j.cc_sel == []
    st.fim()                                                 # soltou: fim da interação do estilo
    assert j.cc_sel == [no]


def test_arrastar_gira_e_nao_seleciona(j, monkeypatch):  # noqa: F811
    m = _modelo(j, monkeypatch)
    no = next(iter(m.juntas))
    j.abrir_carga_clique("no")
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: no if alvo == "nos" else None)
    st = _Estilo()
    it = _It(100, 100, st)
    j._clique_tela(it, None)
    it.pos = (160, 130)
    st.fim()
    assert j.cc_sel == []
