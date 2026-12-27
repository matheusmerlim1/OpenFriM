"""Bolinhas de canto do Membro estrutural (rodada 52 de organização: tiradas de interface/esboco/acoes_grupos.py, 367
linhas): cada encontro das linhas do membro ganha uma bolinha na prévia; clicar abre o popup de canto (o mesmo do
botão Canto); a escolha vale na prévia e vai para e["cantos"] no ✓. Mesmo texto de antes; AcoesGruposMixin herda
AcoesCantoMembroMixin, então os métodos continuam no ControleEsboco."""
from __future__ import annotations

import numpy as np

from interface.esboco import membro_grupos as MGU
from nucleo import esboco as S
from nucleo.esboco_modelo import membro_grupos as MG


class AcoesCantoMembroMixin:
    """Bolinhas de canto do Membro estrutural (parte de ControleEsboco, por AcoesGruposMixin)."""

    # ---- bolinhas de canto ------------------------------------------------------------------------------------------
    def _de_linha(self) -> dict:
        return {k: g["nome"] for g in self.gr_grupos() for k in g["linhas"]}

    def bolinhas_membro(self) -> list[tuple[np.ndarray, list[int]]]:
        """[(ponto, linhas)] dos encontros das linhas do membro (painel aberto no modo Linhas)."""
        from interface.esboco import membro_coordenadas as MC
        if not self.membro or MC.modo(self.pmb) != MC.LINHAS:
            return []
        ks = [k for k in self._de_linha() if k < len(self.linhas)]
        return MG.encontros(self.linhas, ks)

    def valores_canto_membro(self, p, ks) -> dict | None:
        """Canto do encontro: escolha da bolinha nesta sessão > gravado no modelo (botão Canto / ✓ anterior; o
        "auto" segue o padrão atual do grupo) > padrão do grupo."""
        v = self._cantos_membro.get(MG.chave_ponto(p))
        if v is not None:
            return v
        c = MG.canto_do_modelo(self.m, S.esboco_do_modelo(self.m), p, ks)
        if c is not None and not c.get("auto"):
            return c
        return MG.canto_padrao(self.gr_grupos(), self._de_linha(), ks)

    def clique_bolinha_membro(self, x, y, tol_px: float = 8.0) -> bool:
        bs = self.bolinhas_membro()
        if not bs:
            return False
        d = np.linalg.norm(self._tela([p for p, _ in bs]) - np.array([x, y], float), axis=1)
        i = int(np.argmin(d))
        return self.abrir_canto_membro(i) if d[i] < tol_px else False

    def abrir_canto_membro(self, i: int) -> bool:
        """Bolinha i clicada: popup de canto (o mesmo do botão Canto) junto dela."""
        bs = self.bolinhas_membro()
        if not 0 <= i < len(bs):
            return False
        p, ks = bs[i]
        chave = MG.chave_ponto(p)
        v = dict(self.valores_canto_membro(p, ks) or {"tratamento": "nenhum", "folga": 0.0, "ligacao": "rigida",
                                                     "juntar": False})
        ordem = [k for k in v.get("ordem", []) if k in ks]
        v["ordem"] = ordem + [k for k in ks if k not in ordem]
        de = self._de_linha()
        nomes = {k: f"{MGU.nome_segmento(k, self.linhas[k])} ({de.get(k, '')})" for k in ks}
        nomes["_no"] = f"({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f})"
        pc = self._popup_membro()
        self._canto_membro_aberto = (chave, self._cantos_membro.get(chave))
        pc.carregar({"no": chave, **v}, nomes)
        x, y = self._tela([p])[0]
        vista = self.j.vista
        dpr = vista.devicePixelRatioF() or 1.0
        pc.mostrar_em(x / dpr, vista.height() - y / dpr)
        self.j.log(f"Canto {nomes['_no']}: escolha o acabamento (vale na prévia); ✓ do popup guarda, o ✓ do "
                   "membro grava — o botão Canto mostra a mesma escolha.")
        self.j.desenhar()
        return True

    def _popup_membro(self):
        pc = getattr(self, "_pc_membro", None)
        if pc is None:
            from interface.esboco.popup_canto import PopupCanto
            pc = self._pc_membro = PopupCanto(self.j.vista)
            pc.mudou.connect(self._pc_membro_mudou)
            pc.ok.connect(self._pc_membro_ok)
            pc.cancelar.connect(self._pc_membro_cancelar)
        return pc

    def _pc_membro_mudou(self):
        if self._canto_membro_aberto is not None:
            self._cantos_membro[self._canto_membro_aberto[0]] = self._pc_membro.valores()
            self.j.desenhar()

    def _pc_membro_ok(self):
        if self._canto_membro_aberto is not None:
            self._cantos_membro[self._canto_membro_aberto[0]] = self._pc_membro.valores()
            self.marcar_mudanca()
        self._fechar_popup_membro()
        self.j.desenhar()

    def _pc_membro_cancelar(self):
        if self._canto_membro_aberto is not None:
            chave, antes = self._canto_membro_aberto
            if antes is None:
                self._cantos_membro.pop(chave, None)
            else:
                self._cantos_membro[chave] = antes
        self._fechar_popup_membro()
        self.j.desenhar()

    def _fechar_popup_membro(self):
        self._canto_membro_aberto = None
        pc = getattr(self, "_pc_membro", None)
        if pc is not None:
            pc.hide()
