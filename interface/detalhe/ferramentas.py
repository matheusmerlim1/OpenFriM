"""Ferramentas de clique na folha do detalhamento (como os comandos do desenho do SOLIDWORKS). Esc sai.

    balao            — clique numa barra: balão com o número do item da lista de corte daquela barra
    nota             — clique onde a nota vai
    vista:<tipo>     — Inserir vista (paleta de vistas): clique onde ela vai
    projetada        — Vista projetada: escolha a vista-mãe (ou já selecionada) e clique ao lado/acima/abaixo dela
    cota             — Cota inteligente: clique 2 nós e depois onde a cota fica (acima/abaixo = horizontal, ao lado =
                       vertical, na diagonal = alinhada); clicar 2× o mesmo nó = cota de elevação (EL)
    cota_ang         — Cota angular: vértice e as 2 pontas, depois onde o arco fica
    cadeia / base    — Cota em cadeia / de linha de base: clique os nós (2 ou mais) e, longe dos nós, onde ela fica
    ocultar_barras   — clique nas barras de uma vista para escondê-las nela
    detalhe          — Chamada de detalhe: clique no que se detalha (círculo + símbolo com o nº do detalhe)
    chamada          — Nota com chamada: clique onde a seta aponta e escreva o texto (arg = cor, ex. vermelha)
    corte            — Vista em corte: 2 cliques na vista ortogonal (linha horizontal/vertical; setas à esquerda)
    solda            — Símbolo de solda: clique na junta (a seta aponta) e escreva a dimensão do filete"""
from __future__ import annotations

import numpy as np

from interface.detalhe import acoes
from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TOL_BARRA = 4.0            # mm de papel: clique a até isto de uma barra a escolhe
TOL_NO = 3.0               # mm de papel: clique a até isto de um nó o escolhe

AJUDA = {"balao": "Balão: clique numa barra de uma vista (Esc sai)",
         "nota": "Nota: clique onde a nota vai (Esc sai)",
         "vista": "Inserir vista: clique onde a vista vai (Esc sai)",
         "projetada": "Vista projetada: clique na vista-mãe e depois ao lado, acima ou abaixo dela (Esc sai)",
         "cota": "Cota inteligente: clique 2 nós e depois onde a cota fica; o mesmo nó 2× = elevação (Esc sai)",
         "cota_ang": "Cota angular: clique o vértice, as 2 pontas e onde o arco fica (Esc sai)",
         "cadeia": "Cota em cadeia: clique os nós e, longe deles, onde a cota fica (Esc sai)",
         "base": "Cota de linha de base: clique os nós (o 1º é a base) e, longe deles, onde a cota fica (Esc sai)",
         "ocultar_barras": "Ocultar barras: clique nas barras da vista (Esc sai)",
         "detalhe": "Chamada de detalhe: clique no que vai ser detalhado (Esc sai)",
         "chamada": "Nota com chamada: clique onde a seta aponta (Esc sai)",
         "corte": "Vista em corte: clique o início e o fim da linha de corte numa vista ortogonal (Esc sai)",
         "solda": "Símbolo de solda: clique na junta para onde a seta aponta (Esc sai)"}


class Ferramentas:
    def __init__(self, ed):
        self.ed = ed
        self.ativa = None
        self.arg = None
        self.pontos: list = []             # (vista, nó, ponto local) já clicados
        ed.ferramentas = self

    def ativar(self, nome: str | None, arg=None):
        self.ativa, self.arg, self.pontos = nome, arg, []
        if nome == "projetada" and arg is None:
            sel = [it for it in self.ed.selecionados() if it.tipo == "vista"]
            self.arg = sel[0].dados["id"] if sel else None
        self.ed.vista.ferramenta = nome
        txt = AJUDA.get(str(nome).split(":")[0]) if nome else None
        self.ed.lb_status.setText(I.t(txt) if txt else self.ed._resumo())

    def papel(self, p) -> tuple[float, float]:
        H = F.tamanho(self.ed.des.folhas[self.ed.k].formato)[1]
        return float(p.x()), float(H - p.y())

    @property
    def folha(self):
        return self.ed.des.folhas[self.ed.k]

    def clique(self, p):
        x, y = self.papel(p)
        self.clique_papel(x, y)

    def clique_papel(self, x: float, y: float):
        from interface.detalhe import acoes_folhas as AF
        a = self.ativa or ""
        ed = self.ed
        if a == "nota":
            t = ed.texto(I.t("Nota"), I.t("Texto da nota"), "")
            if t:
                acoes.nova_nota(ed, self.folha.id, (x, y), t)
        elif a == "balao":
            achou = barra_no_ponto(self.folha, x, y)
            if achou is None:
                ed.lb_status.setText(I.t("Nenhuma barra perto do clique: clique sobre uma barra da vista"))
                return
            v, f, (lx, ly) = achou
            acoes.balao_usuario(ed, v.id, f, (lx + 10.0, ly + 10.0))
        elif a.startswith("vista:"):
            AF.inserir_vista(ed, self.folha.id, a.split(":", 1)[1], (x, y))
            self.ativar(None)
        elif a == "projetada":
            self._projetada(x, y)
        elif a == "ocultar_barras":
            achou = barra_no_ponto(self.folha, x, y)
            if achou is not None and (self.arg is None or achou[0].id == self.arg):
                AF.ocultar_barras(ed, achou[0].id, [achou[1]])
        elif a in ("cota", "cota_ang", "cadeia", "base"):
            self._cota(x, y)
        elif a == "detalhe":
            acoes.nova_chamada(ed, self.folha.id, "detalhe", (x, y), vista=vista_no_ponto(self.folha, x, y))
        elif a == "corte":
            self._corte(x, y)
        elif a == "chamada":
            t = ed.texto(I.t("Nota com chamada"), I.t("Texto da nota"), "")
            if t:
                acoes.nova_chamada(ed, self.folha.id, "nota", (x, y), t, self.arg)
        elif a == "solda":
            t = ed.texto(I.t("Símbolo de solda"), I.t("Dimensão do filete (mm)"), "5")
            if t and t.strip():
                acoes.nova_chamada(ed, self.folha.id, "solda", (x, y), t.strip())

    def _corte(self, x, y):
        """1º clique: início (numa vista); 2º: fim — a linha fica horizontal ou vertical (a maior direção)."""
        if not self.pontos:
            v = vista_no_ponto(self.folha, x, y)
            if v is None or v.nome == "iso":
                self.ed.lb_status.setText(I.t("Clique numa vista ortogonal (a vista-mãe)"))
                return
            self.pontos = [(v, (x, y))]
            return
        v, (x0, y0) = self.pontos[0]
        self.pontos = []
        b = (x, y0) if abs(x - x0) >= abs(y - y0) else (x0, y)
        if not acoes.novo_corte(self.ed, self.folha.id, v, (x0, y0), b):
            self.ed.lb_status.setText(I.t("Essa linha não dá uma vista padrão: desenhe na horizontal ou vertical"))

    def _projetada(self, x, y):
        from interface.detalhe import acoes_folhas as AF
        vs = {v.id: v for v in self.folha.vistas}
        if self.arg not in vs:
            v = vista_no_ponto(self.folha, x, y)
            if v is None or v.nome == "iso":
                self.ed.lb_status.setText(I.t("Clique numa vista ortogonal (a vista-mãe)"))
                return
            self.arg = v.id
            self.ed.lb_status.setText(I.t("Agora clique ao lado, acima ou abaixo da vista-mãe"))
            return
        if AF.vista_projetada(self.ed, vs[self.arg], (x, y)) is None:
            self.ed.lb_status.setText(I.t("Não há vista projetada nessa direção"))
            return
        self.ativar(None)

    def _cota(self, x, y):
        from interface.detalhe import acoes_folhas as AF
        from nucleo.detalhe import cotas_usuario as CU
        a = self.ativa
        achou = no_no_ponto(self.ed.m, self.folha, x, y)
        mesma = achou is not None and (not self.pontos or achou[0].id == self.pontos[0][0].id)
        if a == "cota" and len(self.pontos) == 1 and mesma and achou[1] == self.pontos[0][1]:
            AF.nova_cota(self.ed, self.pontos[0][0].id, "el", [achou[1]], lado=4.0)
            self.pontos = []
            return
        precisa = {"cota": 2, "cota_ang": 3}.get(a)
        if achou is not None and mesma and (precisa is None or len(self.pontos) < precisa):
            self.pontos.append(achou)
            self.ed.lb_status.setText(I.t("{} nó(s) escolhido(s)").format(len(self.pontos)))
            return
        if len(self.pontos) < 2 or (precisa and len(self.pontos) < precisa):
            self.ed.lb_status.setText(I.t("Clique sobre um nó (ponta de barra) da mesma vista"))
            return
        v = self.pontos[0][0]
        nos = [n for _, n, _ in self.pontos]
        s = (x - v.centro[0], y - v.centro[1])
        if a == "cota_ang":
            o = np.asarray(self.pontos[0][2])
            AF.nova_cota(self.ed, v.id, "ang", nos, lado=float(np.hypot(*(np.asarray(s) - o))))
        else:
            p, q = self.pontos[0][2], self.pontos[1][2]
            modo = CU.modo_pela_posicao(p, q, s)
            if a != "cota" and modo == "a":
                modo = "h" if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else "v"
            lado = CU.lado_pela_posicao(modo, p, q, s)
            AF.nova_cota(self.ed, v.id, "lin", nos, modo, lado, None if a == "cota" else a)
        self.pontos = []


def _local(v, x, y):
    return x - v.centro[0], y - v.centro[1]


def vista_no_ponto(fo, x: float, y: float):
    for v in fo.vistas:
        hw, hh = v.meia
        lx, ly = _local(v, x, y)
        if abs(lx) <= hw + 2 and abs(ly) <= hh + 2:
            return v
    return None


def no_no_ponto(m, fo, x: float, y: float):
    """(vista, nó, ponto local) do nó (ponta de barra) mais perto de (x, y), a até TOL_NO; senão None."""
    melhor = None
    for v in fo.vistas:
        if not len(v.geo.barras):
            continue
        lx, ly = _local(v, x, y)
        pts = ((v.geo.eixos - [v.cx, v.cy]) / v.escala).reshape(-1, 2)
        d = np.hypot(pts[:, 0] - lx, pts[:, 1] - ly)
        k = int(np.argmin(d))
        if d[k] <= TOL_NO and (melhor is None or d[k] < melhor[0]):
            b = m.barras[v.geo.barras[k // 2]]
            melhor = (float(d[k]), v, b["i"] if k % 2 == 0 else b["j"], (float(pts[k, 0]), float(pts[k, 1])))
    return None if melhor is None else melhor[1:]


def barra_no_ponto(fo, x: float, y: float):
    """(vista, barra, ponto local) da barra mais perto de (x, y) no papel, a até TOL_BARRA; senão None."""
    melhor = None
    for v in fo.vistas:
        if not len(v.geo.barras):
            continue
        lx, ly = _local(v, x, y)
        seg = (v.geo.eixos - [v.cx, v.cy]) / v.escala
        a, b = seg[:, 0, :], seg[:, 1, :]
        d = b - a
        L2 = np.maximum((d * d).sum(axis=1), 1e-12)
        t = np.clip(((np.array([lx, ly]) - a) * d).sum(axis=1) / L2, 0, 1)
        q = a + t[:, None] * d
        dist = np.hypot(q[:, 0] - lx, q[:, 1] - ly)
        k = int(np.argmin(dist))
        if dist[k] <= TOL_BARRA and (melhor is None or dist[k] < melhor[0]):
            melhor = (float(dist[k]), v, v.geo.barras[k], (lx, ly))
    return None if melhor is None else melhor[1:]
