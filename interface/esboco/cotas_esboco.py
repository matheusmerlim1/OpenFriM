"""Cotas do esboço (Cota inteligente do SOLIDWORKS): plano da cota, cotar a seleção, clique que coloca a cota e a
caixa Modificar, editar cota e o comprimento da seleção na barra de status. Base do RelacoesMixin (parte de
ControleEsboco)."""
from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QDialog
from nucleo import cota_geo as CG
from interface.esboco_dialogos import DialogoCotaSel
from nucleo import esboco as S
from nucleo import esboco_rel as R


class CotasEsbocoMixin:
    """Cotas do esboço (Cota inteligente do SOLIDWORKS). (parte de ControleEsboco, base do RelacoesMixin)."""

    def plano_da_cota(self, refs, pos=None):
        """Plano em que a cota fica: o do esboço; no esboço 3D — ou se a entidade sai do plano do esboço (cota do
        esboço 3D vista num esboço 2D) — um plano que passa pela própria entidade (23/dez: a altura da coluna saía
        achatada no pé dela, no plano do piso)."""
        if self.plano is None or (not self.modo3d and CG.no_plano(self.m, refs, self.plano)):
            return self.plano
        return CG.plano_cota(self.m, refs, self.plano, pos)

    def _base_pl(self):
        p = self.plano
        return None if (p is None or self.modo3d) else (p.origem, p.u, p.v)

    def editar_cota(self, k: int, valor: float | None = None):
        c = S.esboco_do_modelo(self.m)["cotas"][k]
        if valor is None:
            un = "°" if c["tipo"] in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS.get(c["tipo"], c["tipo"]), c["valor"], un)
            if not ok:
                return False
        return self._cotar(c["tipo"], c["refs"], valor, c.get("base"))

    def _cotar(self, tipo, refs, valor, base=None):
        base = base if base is not None else self._base_pl()
        self.marco()
        try:
            alvo = R.alvo_angulo(self.m, refs, valor, base) if tipo == "angulo" else None
            R.adicionar_cota(self.m, tipo, refs, valor, base=base, alvo=alvo)
        except ValueError as ex:
            self.historico.pop()
            self._aviso("Cota", str(ex))
            return False
        self._depois_de_mudar(f"Cota: {R.COTAS[tipo]} {', '.join(refs)} = {valor:g}")
        return True

    def cotar_selecao(self, refs: list[str] | None = None, tipo: str | None = None, valor: float | None = None):
        """Cota inteligente de 1 ou 2 entidades. Linha sozinha: diálogo de comprimento e ângulo."""
        refs = self.refs_sel() if refs is None else refs
        if not 1 <= len(refs) <= 2:
            self._aviso("Cota inteligente", "selecione 1 ou 2 entidades")
            return False
        if len(refs) == 1 and refs[0][0] == "L" and "." not in refs[0] and tipo is None:
            k = next(i for i, ln in enumerate(self.linhas) if f"L{ln['id']}" == refs[0])
            return self.dialogo_cota(k)
        if not R.cotas_possiveis(self.m, refs):
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        if tipo is None or valor is None:
            d = DialogoCotaSel(self.j, self.m, refs, self._base_pl())
            if d.exec() != QDialog.Accepted:
                return False
            tipo, valor = d.tipo(), d.valor()
        return self._cotar(tipo, refs, valor)

    def medida_sel(self, limpar: bool = False) -> str:
        """Como o SOLIDWORKS: linha selecionada → "Comprimento: … mm" no canto inferior direito (várias: soma)."""
        from PySide6.QtWidgets import QLabel
        lb = getattr(self, "_lb_medida", None)
        if lb is None:
            lb = self._lb_medida = QLabel("")
            self.j.statusBar().addPermanentWidget(lb)
        ls = [] if limpar else [self.linhas[k] for k in self.sel if k < len(self.linhas)]
        Ls = [float(np.linalg.norm(np.asarray(ln["b"], float) - np.asarray(ln["a"], float))) for ln in ls]
        txt = "" if not Ls else (f"Comprimento: {Ls[0]:.2f} mm" if len(Ls) == 1 else
                                 f"Comprimento total: {sum(Ls):.2f} mm ({len(Ls)} linhas)")
        lb.setText(txt.replace(".", ","))
        return lb.text()

    def _clique_cota(self, x, y):
        """Cota inteligente (SOLIDWORKS): clique na entidade (ou em duas); o clique seguinte num lugar vazio coloca a
        cota ali e abre a caixa Modificar. Entre dois pontos o lugar escolhe: acima/abaixo horizontal, ao lado
        vertical, na diagonal alinhada."""
        ref = self.entidade_na_tela(x, y)
        colocar = ref is None or len(self._cota_pend) == 2 or (self._cota_pend and ref == self._cota_pend[-1])
        pc = self.plano_da_cota(self._cota_pend) if colocar else self.plano
        q = pc.raio(*self._raio(x, y)) if pc is not None else None
        uv = None if q is None else pc.para_2d(q)
        if colocar:
            if not self._cota_pend or uv is None:
                return None
            refs, self._cota_pend = self._cota_pend, []
            pts = [r for r in refs if "." in r or r[0] in "PO"]
            return self.cotar_em(pts + [r for r in refs if r not in pts], uv, plano=pc)
        self._cota_pend.append(ref)
        self.pe.rel.lb_sel.setText(f"Cota: {', '.join(self._cota_pend)} — clique onde a cota fica"
                                   + (" (ou noutra entidade)" if len(self._cota_pend) == 1 else ""))
        self.j.desenhar()
        return None

    def cotar_em(self, refs: list[str], uv, valor: float | None = None, plano=None):
        """Cria a cota das entidades `refs` colocada em `uv` (do `plano`, por padrão o do esboço). Valor: caixa
        Modificar com o valor atual."""
        plano = plano or self.plano
        try:
            tipo, refs = CG.tipo_e_refs(self.m, refs, plano, uv)   # o lugar do cursor escolhe (SOLIDWORKS)
        except ValueError:
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        base = self._base_pl()
        if base is None and tipo in ("distancia_h", "distancia_v"):    # esboço 3D: entre dois pontos = distância real
            tipo = "distancia"
        try:
            atual = R.valor_atual(self.m, tipo, refs, base)
        except Exception:                                           # noqa: BLE001
            atual = 0.0
        if valor is None:
            un = "°" if tipo in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS[tipo], abs(atual) if tipo not in ("angulo", "angulo_eixo")
                                          else atual, un)
            if not ok:
                return False
        if not self._cotar(tipo, refs, valor):
            return False
        c = next(c for c in S.esboco_do_modelo(self.m)["cotas"] if c["tipo"] == tipo and c["refs"] == list(refs))
        c["pos"] = plano.para_3d(uv)
        self.j.desenhar()
        return True
