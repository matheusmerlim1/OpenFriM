"""Andaime tubo a tubo na vista: Ajustar tubo (os tubos clicados passam a N tubos juntos de Ø × parede — 3 tubos
viram 2 ou 5 sem redesenhar), Remover tubo e Incluir tubo (entre dois pontos: nó, meio de barra ou
coordenada X, Y, Z digitada — 19/dez —, na feature escolhida, numa feature NOVA "Tubos-N" ou fora delas). Cada
clique pega o TUBO inteiro da feature (mesmo partido em várias barras) e o que se muda fica guardado na feature:
vale quando ela for refeita.
Mesmo PropertyManager e cliques/✓/✗ das ferramentas de soldagem (acoes_soldagem)."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A
from nucleo import trelica3d as T3
from nucleo.unidades_texto import ponto_mm

_N = ("tubos", "Tubos juntos (feixe)", "num", 1, (1.0, 20.0, "", 0))
_D = ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1))
_T = ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1))
PAPEIS = {p: p.capitalize() for p in A.PAPEIS} | {"banzo": "Banzo"}
AUTO, SOLTA, NOVA = "auto", "solta", "nova"
_DICA_PT = "X; Y; Z em mm (ou \"X, Y, Z\" colado) — ou clique num nó/barra na vista"
PONTOS = ("ponto_a", "ponto_b")


def destinos(m) -> dict:
    """Opções de "Feature de destino": automática, cada feature de tubos do modelo, uma feature nova (Tubos-N, que
    aparece na árvore e recebe os próximos tubos) e fora das features."""
    return {AUTO: "Automática (feature dos pontos)",
            **{t["nome"]: t["nome"] for t in T3.lista(T3._e(m))},
            NOVA: "Nova feature (Tubos-N)",
            SOLTA: "Nenhuma: tubo solto (fora das features)"}


def _fmt(p) -> str:
    from interface.editor_abas.util import fmt
    return "; ".join(fmt(float(c), 1) for c in p)

CONF_TUBOS = {
    "tubo": ("Ajustar tubo", "Clique nos tubos (clique de novo tira). Todos passam a ter o nº de tubos juntos e o "
             "tubo dados — ex.: 3 tubos viram 2 ou 5. Fica guardado mesmo se o andaime for refeito.", [_N, _D, _T]),
    "remover_tubo": ("Remover tubo", "Clique nos tubos que saem (clique de novo tira da seleção). Continuam fora "
                     "quando o andaime/treliça for refeito.", []),
    "incluir_tubo": ("Incluir tubo", "Clique em dois pontos — nó ou barra (vale o MEIO da barra, que é dividida "
                     "ali): o tubo novo liga os dois e entra na feature desses pontos. Ex.: travessa intermediária "
                     "do meio de uma longarina ao meio da outra. Ou digite X; Y; Z de cada ponta e escolha a "
                     "feature de destino (\"Nova feature\" cria a Tubos-N na árvore).",
                     [("destino", "Feature de destino", "opcao", AUTO, destinos),
                      ("ponto_a", "Ponto 1 (X; Y; Z)", "texto", "", _DICA_PT),
                      ("ponto_b", "Ponto 2 (X; Y; Z)", "texto", "", _DICA_PT),
                      ("papel", "Função", "opcao", "diagonal", PAPEIS), _N, _D, _T]),
}
MODOS_TUBOS = tuple(CONF_TUBOS)


def _tubo_da_secao(s: dict | None):
    """(n, D, t) de uma seção tubular (TUBO … ou Pipe do catálogo); None se não for tubo."""
    if not s or s.get("Shape", s.get("forma")) != "Pipe":
        return None
    return int(s.get("Tubos", 1)), float(s.get("t3", s.get("D", 0))), float(s.get("tw", s.get("t", 0)))


class AcoesTubosMixin:
    """Ajustar / remover / incluir tubo. (parte de ControleEsboco)."""

    def clique_tubo(self, x, y) -> bool:
        j, m, modo, fs = self.j, self.m, self.ferr_solda, self._fs
        if modo == "incluir_tubo":
            n = j.entidade_na_tela(x, y, "nos")
            f = j.entidade_na_tela(x, y, "barras") if n is None else None
            if n is None and f is None:
                j.log("Incluir tubo: clique num nó ou numa barra (meio).")
                return False
            ref, p = (f"nó {n}", m.juntas[n]) if n is not None else \
                (f"meio da barra {f}", (m.juntas[m.barras[f]["i"]] + m.juntas[m.barras[f]["j"]]) / 2)
            pts = fs.setdefault("pontos", [])
            if any(r == ref for r, _ in pts):
                pts[:] = [(r, q) for r, q in pts if r != ref]
            else:
                pts[:] = (pts + [(ref, p.copy())])[-2:]
            self._fs_pts = [q for _, q in pts]
            self.pfs.definir_sel(" → ".join(r for r, _ in pts) or "—")
            self._escrever_pontos()
            j.desenhar()
            return True
        f = j.entidade_na_tela(x, y, "barras")
        if f is None:
            j.log(f"{CONF_TUBOS[modo][0]}: clique num tubo (barra).")
            return False
        bs = fs.setdefault("barras", [])
        mesmo = self._mesmo_tubo(f)                            # o tubo inteiro, mesmo partido em várias barras
        if f in bs:
            bs[:] = [b for b in bs if b not in mesmo]
        else:
            bs += [b for b in mesmo if b not in bs]
            tubo = _tubo_da_secao(m.secoes.get(m.barras[f]["secao"]))
            if modo == "tubo" and tubo and len(bs) == len(mesmo):   # 1º tubo: o PropertyManager mostra o que ele é
                for k, v in zip(("tubos", "diametro", "parede"), tubo):
                    self.pfs.definir(k, v)
        self._fs_pts = [(m.juntas[m.barras[b]["i"]] + m.juntas[m.barras[b]["j"]]) / 2 for b in bs if b in m.barras]
        t = T3.da_barra(m, f)
        self.pfs.definir_sel(f"{len(bs)} barra(s)" + (f" — {t['nome']}" if t else "") if bs else "—")
        j.desenhar()
        return True

    def _mesmo_tubo(self, f: int) -> list[int]:
        m = self.m
        t = T3.da_barra(m, f)
        k = T3.chave_da_barra(m, t, f) if t else None
        if k is None:
            return [f]
        return [b for b in t["barras"] if b in m.barras and T3.chave_da_barra(m, t, b) == k]

    def aplicar_tubo(self) -> bool:
        """✓: ajusta, remove ou inclui (Ctrl+Z desfaz)."""
        j, m, modo, fs = self.j, self.m, self.ferr_solda, self._fs
        v = self.pfs.valores()
        if modo == "incluir_tubo":
            if len(fs.get("pontos", [])) != 2:
                j.log("Incluir tubo: clique em DOIS pontos — nó ou barra (Esc cancela).")
                return False
        elif not fs.get("barras"):
            j.log(f"{CONF_TUBOS[modo][0]}: clique nos tubos primeiro (Esc cancela).")
            return False
        j.marco()
        try:
            if modo == "remover_tubo":
                n = T3.remover_tubos(m, fs["barras"])
                j.log(f"Remover tubo: {n} tubo(s) tirado(s).")
            elif modo == "tubo":
                n = T3.ajustar_tubos(m, fs["barras"], int(v["tubos"]), v["diametro"], v["parede"])
                j.log(f"Ajustar tubo: {n} tubo(s) → {int(v['tubos'])} × Ø{v['diametro']:g} × {v['parede']:g} mm.")
            else:
                a, b = (q for _, q in fs["pontos"])
                dest = v.get("destino") or AUTO
                nome = T3.incluir_tubo(m, a, b, v["papel"], int(v["tubos"]), v["diametro"], v["parede"],
                                       nome=None if dest in (AUTO, SOLTA, NOVA) else dest, solta=dest == SOLTA,
                                       nova_feature=dest == NOVA)
                j.log(f"Incluir tubo: {int(v['tubos'])} × Ø{v['diametro']:g} × {v['parede']:g} mm"
                      + (f" em {nome}." if nome else " (barra solta)."))
                if dest == NOVA:                              # os próximos tubos vão para a feature criada
                    self.destino_tubos(nome)
        except ValueError as ex:
            j.log(f"{CONF_TUBOS[modo][0]}: {ex}.")
            return False
        return True

    def destino_tubos(self, nome: str):
        """Relê a lista "Feature de destino" (com as features criadas) e escolhe `nome`."""
        cb = self.pfs.campos.get("destino")
        if cb is None:
            return
        cb.blockSignals(True)
        cb.clear()
        for dado, txt in destinos(self.m).items():
            cb.addItem(txt, dado)
        cb.setCurrentIndex(max(0, cb.findData(nome)))
        cb.blockSignals(False)

    def editar_tubos(self, t: dict) -> bool:
        """Feature Tubos-N aberta (árvore ou clique num tubo dela): Incluir tubo com ela como destino."""
        if self.ferr_solda != "incluir_tubo":
            self.iniciar_solda("incluir_tubo")
        self._fs, self._fs_pts = {}, []
        self._escrever_pontos()
        self.destino_tubos(t["nome"])
        self.pfs.definir_sel(f"Editando {t['nome']} — clique em dois pontos (ou digite X; Y; Z) para incluir mais "
                             "um tubo; Remover/Ajustar tubo mexem nos que ela tem")
        self.j.desenhar()
        return True

    # ---- Incluir tubo: pontas digitadas (19/dez) -------------------------------------------------------------------
    def _escrever_pontos(self):
        """Pontas clicadas → campos X; Y; Z (sem disparar a leitura de volta)."""
        pts = self._fs.get("pontos", [])
        for k, ch in enumerate(PONTOS):
            w = self.pfs.campos.get(ch)
            if w is not None:
                w.blockSignals(True)
                w.setText(_fmt(pts[k][1]) if k < len(pts) else "")
                w.setStyleSheet("")
                w.blockSignals(False)

    def pontos_digitados(self):
        """Campos X; Y; Z → pontas do tubo (a que bate com a clicada continua "nó N"/"meio da barra N"); campo que
        não é ponto fica vermelho, com o erro na dica, e não muda a ponta."""
        cs, fs = self.pfs.campos, self._fs
        if self.ferr_solda != "incluir_tubo" or not all(ch in cs for ch in PONTOS):
            return
        velhos = list(fs.get("pontos", []))
        novos = []
        for k, ch in enumerate(PONTOS):
            w, txt = cs[ch], cs[ch].text().strip()
            w.setStyleSheet("")
            w.setToolTip(_DICA_PT)
            if not txt:
                continue
            try:
                p = np.array(ponto_mm(txt), float)
            except ValueError as ex:
                w.setStyleSheet("QLineEdit { color: #c62828; }")
                w.setToolTip(str(ex))
                if k < len(velhos):
                    novos.append(velhos[k])
                continue
            ant = velhos[k] if k < len(velhos) else None
            novos.append(ant if ant is not None and np.linalg.norm(ant[1] - p) <= 0.06 else (f"({_fmt(p)})", p))
        fs["pontos"] = novos
        self._fs_pts = [q for _, q in novos]
        self.pfs.definir_sel(" → ".join(r for r, _ in novos) or "—")
        pl = getattr(self.j, "vista", None)
        if pl is not None:                                    # bolinhas das pontas (a prévia do tubo vem depois)
            pl.remove_actor("solda_sel")
            if novos:
                import pyvista as pv
                pl.add_mesh(pv.PolyData(np.array(self._fs_pts, float)), color="#ff6f00", point_size=14,
                            render_points_as_spheres=True, pickable=False, name="solda_sel", reset_camera=False)
