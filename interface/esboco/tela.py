"""Da tela para o plano: pontos, linhas sob o cursor e duplo clique."""
from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QDialog
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from interface.esboco.dialogos import DialogoCota
from interface.esboco.constantes import LINHA_TIPO


class TelaMixin:
    """Da tela para o plano: pontos, linhas sob o cursor e duplo clique. (parte de ControleEsboco)."""

    # ---- da tela para o plano ------------------------------------------------------------------------------------
    def _tela(self, P):
        ren = self.j.vista.renderer
        out = []
        for q in P:
            ren.SetWorldPoint(*q, 1.0)
            ren.WorldToDisplay()
            out.append(ren.GetDisplayPoint()[:2])
        return np.array(out, float).reshape(-1, 2)

    def _raio(self, x, y):
        ren = self.j.vista.renderer
        r = []
        for z in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, z)
            ren.DisplayToWorld()
            w = ren.GetWorldPoint()
            r.append(np.array(w[:3]) / w[3])
        return r

    def ponto(self, x, y, tol_px: float = 12.0, ignorar=None):
        """Clique/cursor (pixels) → (uv, relação "H"/"V"/"", encaixe "ponta"/"meio"/"nó"/"grade"/"")."""
        p = self.plano
        self._snap3d = None
        self._snap_ref = None
        q_cursor = p.raio(*self._raio(x, y))
        if q_cursor is None and not self.modo3d:
            return None
        uv = p.para_2d(q_cursor) if q_cursor is not None else np.zeros(2)
        enc = ""
        livre = self.modo3d and self.base3d == "livre"
        if self.pe.ck_pontos.isChecked() or livre:
            # encaixes como o OSNAP do CADCraft/AutoCAD: ponta > meio > interseção > nó > sobre a linha
            no_pl = [ln for ln in self.linhas if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
            cand = []
            if self.modo3d:                    # esboço 3D: gruda em pontas, meios e nós de qualquer plano
                for ln in self.linhas:
                    cand += [(ln["a"], "ponta", None), (ln["b"], "ponta", None),
                             ((ln["a"] + ln["b"]) / 2, "meio", f"L{ln['id']}")]
                cand += [(c, "nó", None) for c in self.m.juntas.values()]
            for ln in no_pl:
                cand += [(ln["a"], "ponta", None), (ln["b"], "ponta", None),
                         ((ln["a"] + ln["b"]) / 2, "meio", f"L{ln['id']}")]
            e = S.esboco_do_modelo(self.m)
            arcos_pl = [o for o in e["arcos"] if abs(p.distancia(o["c"])) < 1]
            for o in arcos_pl:                                      # arcos: centro e pontas
                cand.append((o["c"], "centro", f"A{o['id']}"))
                if not o.get("circulo"):
                    cand += [(o["a"], "ponta", None), (o["b"], "ponta", None)]
            cand += [(o["p"], "ponta", None) for o in e["pontos"] if abs(p.distancia(o["p"])) < 1]
            if not self.modo3d:                    # outros esboços (outros planos): pontas que tocam este plano
                ids_pl = {ln["id"] for ln in no_pl}
                for ln in self.linhas:
                    if ln["id"] not in ids_pl:
                        cand += [(ln[k], "ponta", None) for k in ("a", "b") if abs(p.distancia(ln[k])) < 1]
                for o in e["arcos"]:
                    if abs(p.distancia(o["c"])) >= 1 and not o.get("circulo"):
                        cand += [(o[k], "ponta", None) for k in ("a", "b") if abs(p.distancia(o[k])) < 1]
            if abs(p.distancia(np.zeros(3))) < 1:  # origem (coincidente com a origem, como no SOLIDWORKS)
                cand.append((np.zeros(3), "origem", "O"))
            seg = [(p.para_2d(ln["a"]), p.para_2d(ln["b"])) for ln in no_pl[:300]]
            for i in range(len(seg)):
                for k in range(i + 1, len(seg)):
                    q = S.intersecao_2d(*seg[i], *seg[k])
                    if q is not None:
                        cand.append((p.para_3d(q), "interseção", None))
            if not self.modo3d:
                cand += [(c, "nó", None) for c in self.m.juntas.values() if abs(p.distancia(c)) < 1]
            self._lembrar_linha(self.linhas if self.modo3d else no_pl, x, y, tol_px, ignorar)
            if ignorar is not None:                                   # arrastando: não gruda nele mesmo
                cand = [c for c in cand if np.linalg.norm(np.asarray(c[0]) - ignorar) > 0.5]
                no_pl = [ln for ln in no_pl if np.linalg.norm(ln["a"] - ignorar) > 0.5
                         and np.linalg.norm(ln["b"] - ignorar) > 0.5]
            prio = {"origem": 0, "ponta": 0, "meio": 1, "centro": 1, "interseção": 2, "nó": 3}
            if cand:
                T = self._tela([c[0] for c in cand])
                d = np.linalg.norm(T - np.array([x, y]), axis=1)
                perto = [k for k in range(len(cand)) if d[k] < tol_px]
                if perto:
                    k = min(perto, key=lambda i: (prio[cand[i][1]], d[i]))
                    uv, enc, self._snap_ref = p.para_2d(cand[k][0]), cand[k][1], cand[k][2]
                    if self.modo3d:
                        self._snap3d = np.asarray(cand[k][0], float)
            if not enc and no_pl:                                    # "mais próximo": cai sobre a linha
                A, B = self._tela([ln["a"] for ln in no_pl]), self._tela([ln["b"] for ln in no_pl])
                c = np.array([x, y], float)
                V = B - A
                s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
                d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
                k = int(np.argmin(d))
                if d[k] < tol_px * 0.6:
                    a2, b2 = p.para_2d(no_pl[k]["a"]), p.para_2d(no_pl[k]["b"])
                    uv = a2 + (b2 - a2) * float(np.clip((uv - a2) @ (b2 - a2) / ((b2 - a2) @ (b2 - a2)), 0, 1))
                    enc = "sobre a linha"
                    self._snap_ref = f"L{no_pl[k]['id']}"
        if livre and not enc:
            return None                        # plano livre: só pontos existentes
        if q_cursor is None and not enc:
            return None
        if not enc and self.pe.ck_grade.isChecked():
            g = self.pe.sp_grade.value()
            uv = np.round(uv / g) * g
            enc = "grade"
        rel = ""
        if self.ini is not None and self.pe.ck_hv.isChecked() and enc in ("grade", "") and \
                self.ferramenta in LINHA_TIPO:
            uv, rel = S.travar_hv(self.ini, uv)
        if not rel and self.ini is not None and not self.modo3d and self.pe.ck_hv.isChecked() and \
                self.ferramenta in LINHA_TIPO:
            rel = C.hv_alinhada(self.ini, uv)          # encaixou num ponto alinhado: também vira H/V
        return np.asarray(uv, float), rel, enc

    def _lembrar_linha(self, linhas, x, y, tol_px, ignorar=None):
        """Linha sob o cursor (SOLIDWORKS): fica destacada com as pontas e o ponto médio à mostra — e continua assim
        ao sair dela, até passar por outra linha — para mirar o meio sem adivinhar onde fica."""
        linhas = [ln for ln in linhas if ignorar is None or (np.linalg.norm(ln["a"] - ignorar) > 0.5
                                                            and np.linalg.norm(ln["b"] - ignorar) > 0.5)]
        if not linhas:
            return
        A, B = self._tela([ln["a"] for ln in linhas]), self._tela([ln["b"] for ln in linhas])
        c = np.array([x, y], float)
        V = B - A
        s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
        d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
        k = int(np.argmin(d))
        if d[k] < tol_px:
            self.dica_linha = linhas[k]

    def linha_na_tela(self, x, y, tol_px: float = 10.0):
        if not self.linhas:
            return None
        A = self._tela([ln["a"] for ln in self.linhas])
        B = self._tela([ln["b"] for ln in self.linhas])
        c = np.array([x, y], float)
        V = B - A
        s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
        d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
        d[[not self._meu(ln) for ln in self.linhas]] = np.inf    # linha de outro esboço não se seleciona
        k = int(np.argmin(d))
        return k if d[k] < tol_px else None

    # ---- ações ---------------------------------------------------------------------------------------------------
    def duplo_clique(self, x, y) -> bool:
        """Duplo clique numa linha (fora da ferramenta Linha/Retângulo): cota inteligente, como no SOLIDWORKS."""
        if self.ativo and not self.membro:
            kc = self.cota_na_tela(x, y)
            if kc is not None:
                self.arrasto = None
                self.cota_sel = kc
                self.editar_cota(kc)
                return True
        if not self.ativo or self.membro or self.ferramenta in ("linha", "retangulo"):
            return False
        k = self.linha_na_tela(x, y)
        if k is None:
            return False
        self.arrasto = None
        self.dialogo_cota(k)
        return True

    def dialogo_cota(self, k: int):
        p = self.plano
        outras = [i for i, ln in enumerate(self.linhas) if i != k and self._meu(ln) and abs(p.distancia(ln["a"])) < 1
                  and abs(p.distancia(ln["b"])) < 1]
        d = DialogoCota(self.j, self.m, p, k, outras)
        if d.exec() == QDialog.Accepted:
            return self.cotar(k, **d.valores())
        return False
