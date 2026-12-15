"""Pau de carga na vista: Treliça (a linha do esboço vira 1, 2, 3 ou 4 tubos com montantes e diagonais), Torre (o
contorno fechado em planta sobe com pilares, horizontais e contraventamentos) e Cabo (estai que só trabalha à
tração). Usa o mesmo PropertyManager e os mesmos cliques/✓/✗ das ferramentas de soldagem (acoes_soldagem)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from interface.esboco.acoes_soldagem import CONF
from nucleo import cabos as CB
from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG

_MM = (10.0, 1e6, " mm", 0)
_SIM_NAO = {True: "Diagonais e montantes rotulados nas pontas", False: "Tudo soldado (ligações rígidas)"}


def _tubos() -> list[str]:
    """Tubos do catálogo próprio para a lista (dá para digitar qualquer perfil do catálogo)."""
    from nucleo.modelador import catalogo_proprio
    return [k for k in catalogo_proprio() if k.startswith("Pipe")] or ["Pipe100STD", "Pipe50STD"]


def _perfis(papeis) -> list[tuple]:
    return [(f"p_{p}", r, "perfil", T3.PADRAO[f"p_{p}"], None) for p, r in papeis]


CONF_TRELICA = {
    "trelica": ("Treliça (N tubos)", "Clique nas linhas do esboço que viram treliça (clique de novo tira). Cada "
                "linha é o eixo da treliça. Linha que já é treliça abre para editar.",
                [("tubos", "Tubos na seção", "opcao", 3, {1: "1 tubo", 2: "2 tubos — treliça plana (em pé)",
                                                          3: "3 tubos — seção triangular",
                                                          4: "4 tubos — seção retangular"}),
                 ("b0", "Largura no início", "num", T3.PADRAO["b0"], _MM),
                 ("h0", "Altura no início", "num", T3.PADRAO["h0"], _MM),
                 ("b1", "Largura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 0)),
                 ("h1", "Altura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 0)),
                 ("painel", "Comprimento do painel", "num", T3.PADRAO["painel"], _MM),
                 ("padrao", "Diagonais", "opcao", "x", TG.PADROES),
                 ("rot", "Giro da seção", "num", 0.0, (-180.0, 180.0, " °", 1)),
                 ("pontas", "Pontas", "opcao", "ambas", TG.PONTAS),
                 ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
                + _perfis((("banzo", "Banzos"), ("montante", "Montantes"), ("diagonal", "Diagonais")))),
    "torre": ("Torre (planta)", "Clique numa linha do contorno fechado em planta (ex.: o retângulo): cada canto vira "
              "um pilar e a torre sobe com a altura dada. Contorno que já é torre abre para editar.",
              [("altura", "Altura", "num", T3.PADRAO["altura"], _MM),
               ("painel", "Altura de cada nível", "num", T3.PADRAO["painel"], _MM),
               ("padrao", "Diagonais nas faces", "opcao", "x", TG.PADROES),
               ("planta", "Contraventamento em planta", "opcao", "nenhum", TG.PLANTA),
               ("apoio", "Pés da torre", "opcao", "nenhum", T3.APOIOS_BASE),
               ("inverter", "Sentido", "opcao", False, {False: "Sobe (normal do plano)", True: "Desce"}),
               ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
              + _perfis((("banzo", "Pilares"), ("montante", "Horizontais"), ("diagonal", "Diagonais"),
                         ("planta", "Planta")))),
    "cabo": ("Cabo (só tração)", "Clique nas linhas do esboço ou nas barras que são cabos (estais, cabo de içamento). "
             "Na análise o cabo comprimido fica frouxo e sai do cálculo. Use o E do cabo dado pelo fabricante.",
             [("diametro", "Diâmetro do cabo", "num", 20.0, (1.0, 500.0, " mm", 1)),
              ("E", "Módulo E (0 = o do aço)", "num", 0.0, (0.0, 3e5, " MPa", 0))]),
}
CONF.update(CONF_TRELICA)                       # mesmos cliques, ✓/✗ e PropertyManager das ferramentas de soldagem


class AcoesTrelicaMixin:
    """Treliça, Torre e Cabo do pau de carga. (parte de ControleEsboco)."""

    def _carregar_trelica(self, modo: str):
        """Campos do PropertyManager com a lista de tubos (perfil: lista editável)."""
        titulo, ajuda, campos = CONF_TRELICA[modo]
        tubos = _tubos()
        self.pfs.carregar(titulo, ajuda, [(c[0], c[1], c[2], c[3], tubos if c[2] == "perfil" else c[4])
                                          for c in campos])

    def clique_trelica(self, x, y) -> bool:
        j, modo = self.j, self.ferr_solda
        k = self.linha_na_tela(x, y)
        ls = self.linhas
        fs = self._fs
        if k is None:
            f = j.entidade_na_tela(x, y, "barras") if modo == "cabo" else None
            if f is None:
                j.log(f"{CONF_TRELICA[modo][0]}: clique numa linha do esboço" + (" ou numa barra." if modo == "cabo"
                                                                                   else "."))
                return False
            bs = fs.setdefault("barras", [])
            bs.remove(f) if f in bs else bs.append(f)
        else:
            lid = ls[k]["id"]
            tipo = {"trelica": "linha", "torre": "torre"}.get(modo)
            feita = next((t for t in T3.lista(S.esboco_do_modelo(self.m)) if t["tipo"] == tipo and lid in t["linhas"]),
                         None) if tipo else None
            if feita is not None:                                  # editar a que já existe
                self._fs = fs = {"editar": feita["nome"], "linhas": list(feita["linhas"])}
                for chave in self.pfs.campos:
                    self.pfs.definir(chave, feita[chave])
            elif modo == "torre":
                if TG.contorno_fechado(ls, k) is None:
                    j.log("Torre: a linha clicada não faz parte de um contorno FECHADO (desenhe o retângulo da planta).")
                    return False
                self._fs = fs = {"linhas": [lid]}
            else:
                fs.pop("editar", None)
                ids = fs.setdefault("linhas", [])
                ids.remove(lid) if lid in ids else ids.append(lid)
        self._fs_pts = self._pts_trelica()
        n_l, n_b = len(fs.get("linhas", [])), len(fs.get("barras", []))
        self.pfs.definir_sel((f"Editando {fs['editar']}" if fs.get("editar") else
                              f"{n_l} linha(s)" + (f", {n_b} barra(s)" if n_b else "")) or "—")
        j.desenhar()
        return True

    def _pts_trelica(self) -> list:
        ls = {ln["id"]: ln for ln in self.linhas}
        pts = [(ls[i]["a"] + ls[i]["b"]) / 2 for i in self._fs.get("linhas", []) if i in ls]
        m = self.m
        return pts + [(m.juntas[m.barras[f]["i"]] + m.juntas[m.barras[f]["j"]]) / 2
                      for f in self._fs.get("barras", []) if f in m.barras]

    def segmentos_previa(self) -> list:
        """Treliça/torre como vai ficar, com os valores atuais do PropertyManager (para a prévia na vista)."""
        modo = self.ferr_solda
        if modo not in ("trelica", "torre") or not self._fs.get("linhas"):
            return []
        t = {**T3.PADRAO, **self.pfs.valores(), "tipo": "torre" if modo == "torre" else "linha",
             "linhas": self._fs["linhas"], "nome": "prévia"}
        try:
            return T3.segmentos(self.m, t)
        except ValueError:
            return []

    def desenhar_trelica(self, pl):
        pl.remove_actor("trelica_previa")
        segs = self.segmentos_previa()
        if segs:
            P = np.array([(a, b) for a, b, _ in segs], float).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(P), color="#00897b", line_width=2, pickable=False,
                        name="trelica_previa")

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) a treliça/torre, ou transforma em cabo as linhas/barras escolhidas."""
        j, m, modo, fs = self.j, self.m, self.ferr_solda, self._fs
        v = self.pfs.valores()
        if not fs.get("linhas") and not fs.get("barras"):
            j.log(f"{CONF_TRELICA[modo][0]}: selecione na vista primeiro (Esc cancela).")
            return False
        j.marco()
        try:
            if modo == "cabo":
                return self._aplicar_cabo(v)
            if fs.get("editar"):
                t = T3.editar(m, fs["editar"], **v)
            else:
                t = T3.nova(m, "torre" if modo == "torre" else "linha", fs["linhas"], **v)
        except ValueError as ex:
            j.log(f"{CONF_TRELICA[modo][0]}: {ex}.")
            return False
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s) — banzos/pilares {t['p_banzo']}, diagonais {t['p_diagonal']}.")
        return True

    def _aplicar_cabo(self, v: dict) -> bool:
        from nucleo.modelador import importar_linhas
        m, fs = self.m, self._fs
        sec = CB.secao_cabo(m, v["diametro"], v["E"] or None)
        ls = {ln["id"]: ln for ln in self.linhas}
        novas = importar_linhas(m, [(ls[i]["a"], ls[i]["b"]) for i in fs.get("linhas", []) if i in ls], sec) \
            if fs.get("linhas") else []
        for f in list(novas) + [f for f in fs.get("barras", []) if f in m.barras]:
            m.barras[f]["secao"] = sec
            CB.definir(m, f)
        n = len(novas) + len(fs.get("barras", []))
        self.j.log(f"Cabo Ø{v['diametro']:g} mm: {n} barra(s) só à tração ({sec}).")
        return True
