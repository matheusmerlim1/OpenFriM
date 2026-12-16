"""Furo como o Hole Wizard do SOLIDWORKS: botão Furo → clique na face da chapa → abre um esboço nessa face com o painel
Furo (abas Tipo e Posições) no PropertyManager do esboço. Posição: o cursor vira o furo e cada clique põe um ponto (com
snap); Esc volta às ferramentas do esboço para linhas de construção, cotas e relações dos pontos (ex.: 50 mm da face do
perfil). Prévia dos furos ao vivo; ✓ do esboço grava o recurso (Furo1…) na chapa com o esboço; o item da árvore reabre
tudo."""
from __future__ import annotations

import numpy as np

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import furos_esboco as FE

LADOS = 32


class AcoesFuroMixin:
    """Furo posicionado por esboço. (parte de ControleEsboco)."""

    furo_ativo: dict | None = None        # {"chapa", "nome" (editando) ou None}

    def ligar_painel_furo(self):
        """Põe o painel Furo no PropertyManager do esboço (escondido fora do Furo)."""
        from interface.esboco.painel_furo import PainelFuro
        self.pfu = PainelFuro()
        self.pe.layout().insertWidget(1, self.pfu)
        self.pfu.mudou.connect(lambda: self.j.desenhar() if self.furo_ativo else None)
        self.pfu.posicao.connect(self._posicao_furo)

    def abrir_furo_na_face(self, c: dict, x, y, d: float = 22.0) -> bool:
        """Clique na chapa com o Furo: esboço novo na face clicada, modo Posição ligado."""
        from nucleo import esboco_face as EF
        r0, r1 = self._raio(x, y)
        achou = EF.face_no_raio(self.m, r0, r1)
        if achou is None:
            self.j.log("Furo: clique numa face da chapa.")
            return False
        self._fechar_pm_solda()
        self.marco()
        plano = EF.plano_da_face(self.m, achou[1]["nome"])
        self.entrar(plano=plano, ferramenta="ponto")
        self._comecar_furo({"chapa": c["nome"], "nome": None}, d, "passante", 0.0)
        return True

    def editar_furo(self, chapa: str, k: int) -> bool:
        """Item Furo da árvore: reabre o esboço do furo com o painel e os valores."""
        c = next((x for x in CH.lista(self.m.esboco or {}) if x["nome"] == chapa), None)
        if c is None or k >= len(c.get("furos_esboco") or []):
            return False
        fe = c["furos_esboco"][k]
        if not self.editar_esboco(fe["esboco"]):
            return False
        self._comecar_furo({"chapa": chapa, "nome": fe["nome"]}, fe["d"], fe["tipo"], fe["prof"])
        self.pfu.bt_posicao.setChecked(False)
        return True

    def _comecar_furo(self, estado, d, tipo, prof):
        self.furo_ativo = estado
        self.pfu.carregar(d, tipo, prof)
        self.pfu.show()
        self.pfu.abas.setCurrentIndex(1)
        self.pfu.bt_posicao.setChecked(self.ferramenta == "ponto")
        self.pe.lb_titulo.setText("Furo — posição" + (f" ({estado['nome']})" if estado["nome"] else ""))
        self.j.log("Furo: Posição — cada clique põe um furo; Esc volta às ferramentas do esboço (linhas, cotas, "
                   "relações). ✓ cria os furos.")
        self._contar_furos()
        self.j.desenhar()

    def _posicao_furo(self, ligado: bool):
        if self.furo_ativo and self.ativo:
            if ligado != (self.ferramenta == "ponto"):
                self.usar("ponto" if ligado else "selecionar")

    def pontos_do_furo(self) -> list[np.ndarray]:
        if not self.furo_ativo or not self.esboco_nome:
            return []
        return FE.pontos(S.esboco_do_modelo(self.m), {"esboco": self.esboco_nome})

    def _contar_furos(self):
        if getattr(self, "pfu", None) is not None:
            self.pfu.lb_n.setText(f"{len(self.pontos_do_furo())} furo(s)")

    def fim_furo(self, manter: bool):
        """Chamado ao sair do esboço: ✓ grava o Furo na chapa; ✗ não muda nada."""
        est, self.furo_ativo = self.furo_ativo, None
        if est is None:
            return None
        self.pfu.hide()
        self.pfu.bt_posicao.setChecked(False)
        self.pe.lb_titulo.setText("Esboço")
        if not manter:
            return None
        e = S.esboco_do_modelo(self.m)
        c = next((x for x in CH.lista(e) if x["nome"] == est["chapa"]), None)
        esboco = getattr(self, "_furo_esboco", None)
        pts = FE.pontos(e, {"esboco": esboco}) if esboco else []
        if c is None or not pts:
            self.j.log("Furo: nenhum ponto de furo — nada criado.")
            return None
        v = self.pfu.valores()
        try:
            fe = FE.definir(c, CH.lista(e), esboco, v["d"], v["tipo"], v["prof"], nome=est["nome"])
        except ValueError as ex:
            self.j.log(f"Furo: {ex}.")
            return None
        CH.reconstruir(self.m, c["nome"])
        self.j.log(f"{fe['nome']}: {len(pts)} furo(s) Ø{fe['d']:g} mm ({FE.TIPOS[fe['tipo']].lower()}) em {c['nome']}.")
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        return fe

    # ---- prévia ------------------------------------------------------------------------------------------------------
    def desenhar_previa_furo(self, pl):
        """Cilindros amarelos atravessando a chapa nos pontos do furo e, no modo Posição, o furo no cursor."""
        if not self.furo_ativo or not self.ativo:
            return
        from interface.previa import desenhar_previa
        c = next((x for x in CH.lista(self.m.esboco or {}) if x["nome"] == self.furo_ativo["chapa"]), None)
        p = CH.plano_da(self.m, c) if c is not None else None
        if p is None:
            return
        self._contar_furos()
        self.pfu.bt_posicao.blockSignals(True)                    # Esc saiu do Ponto: o botão acompanha
        self.pfu.bt_posicao.setChecked(self.ferramenta == "ponto")
        self.pfu.bt_posicao.blockSignals(False)
        v = self.pfu.valores()
        de, ate = CH.faixa(c)
        if v["tipo"] == "cego":
            ate = de + v["prof"] if self.plano is not None and float(self.plano.normal @ p.normal) < 0 else ate
            de = ate - v["prof"]
        pts = list(self.pontos_do_furo())
        cur = None
        if self.ferramenta == "ponto" and self.cursor is not None and self.plano is not None:
            cur = self.plano.para_3d(self.cursor[0])

        def cil(q):
            q2 = p.para_2d(np.asarray(q, float))
            a = np.linspace(0, 2 * np.pi, LADOS, endpoint=False)
            anel = [p.para_3d(q2 + v["d"] / 2 * np.array([np.cos(t), np.sin(t)])) for t in a]
            return {"anel": np.array(anel), "furos": [], "n": p.normal, "de": de - 0.5, "ate": ate + 0.5}
        desenhar_previa(pl, [cil(q) for q in pts], "furo_previa", 0.55)
        if cur is not None:
            desenhar_previa(pl, [cil(cur)], "furo_cursor", 0.3)
