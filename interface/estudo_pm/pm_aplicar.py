"""Aplicar o PropertyManager no modelo (áreas e links; cargas e apoios: painel de cargas, 18/dez)."""
from __future__ import annotations
from nucleo import modelador as M
from nucleo.conversor_sap import Padrao
from interface.estudo_pm.textos import fmt


class AplicarPMMixin:
    """Aplicar o PropertyManager no modelo (áreas e links). (parte de PainelPM)."""

    # ---- aplicar ---------------------------------------------------------------------------------------------
    def aplicar(self) -> str:
        """Grava no modelo o que está no painel. Devolve a mensagem para o log; ValueError se faltar algo."""
        m = self.m
        if not self.sel:
            raise ValueError("Nada selecionado: clique nos " + ("nós" if self.alvo == "nos" else "barras") +
                             " na vista 3D.")
        if self.modo == "material":
            return self.aplicar_material()
        if self.modo == "girar":
            return self.aplicar_girar()
        if self.modo == "link" and self.cinta_dados():
            return self.aplicar_cinta(m)
        if self.modo == "link":
            gdl = self.gdl_link()
            if not any(gdl):
                raise ValueError("Marque pelo menos um grau de liberdade preso.")
            if self.editando and len(self.sel) != 2:
                raise ValueError("Um link liga exatamente dois nós.")
            prop = M.prop_link_para(m, gdl)
            if self.editando:
                M.remover_link(m, self.editando[1])
            ks = M.ligar_nos(m, self.sel, prop, "pares" if self.editando or self.rb_pares.isChecked() else "ao primeiro")
            return f"Link {M.tipo_link(gdl)} ({prop}): {len(ks)} — " + ", ".join(
                f"nós {m.links[k]['i']}–{m.links[k]['j']}" for k in ks)
        if self.modo == "area":
            from nucleo import areas as AR
            cs, av = self.contornos_area()
            if not cs:
                raise ValueError("As barras escolhidas ainda não fecham um contorno. " + " ".join(av))
            nm = self.cb_area_sec.currentData()
            if not nm:
                tipo = self.cb_area_tipo.currentData()
                k = 1
                while f"{tipo.upper()}{k}" in m.secoes_area:
                    k += 1
                nm = f"{tipo.upper()}{k}"
                M.definir_secao_area(m, nm, tipo, M.material_padrao(m) if tipo in AR.COM_RIGIDEZ else "",
                                     self.sp_area_t.value() if tipo in AR.COM_RIGIDEZ else 0.0)
            ja = {tuple(sorted(a["nos"])) for a in m.areas.values()}
            novas = [M.adicionar_area(m, c, nm) for c in cs if tuple(sorted(c)) not in ja]
            if not novas:
                raise ValueError("Esses contornos já têm área.")
            msg = f"Área(s) {', '.join(map(str, novas))} com a seção {nm}"
            if self.ck_area_carga.isChecked():
                p = self.cb_padrao.currentText().strip().replace(" ", "_")
                if not p:
                    raise ValueError("Escolha ou digite o padrão da carga de área.")
                if p not in m.padroes:
                    m.padroes[p] = Padrao(p)
                for k in novas:
                    M.carga_area(m, p, k, self.cb_area_dir.currentText(), self.sp_area_q.value() * 1e-3)
                msg += f"; carga {fmt(self.sp_area_q.value())} kN/m² ({self.cb_area_dir.currentText()}) em {p}"
            return msg + ("" if not av else " — ignorado: " + "; ".join(av))
        raise ValueError(f"o PropertyManager não aplica {self.modo}: use o painel de cargas")
