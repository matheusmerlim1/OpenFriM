"""Recarregar (Ctrl+B), como o Reconstruir do SOLIDWORKS: o botão de setas em círculo à esquerda do ✓ de cada
PropertyManager (ferramentas de andaime/tubo, soldagem, Membro estrutural, Chapa, Plano e o Esboço) e no canto de
confirmação sobre a vista.

- Apagado ao abrir o painel; acende com qualquer alteração (campo, clique na vista que muda a seleção, operação no
  esboço) e apaga de novo depois de recarregar.
- Clique (ou Ctrl+B): aplica os valores AGORA — cria a feature ou refaz a que está sendo editada — e o painel continua
  aberto editando essa mesma feature: a vista mostra o resultado real (tubos, abraçadeiras, barras) e dá para seguir
  ajustando. Recarregar de novo troca o que foi criado (não duplica).
- ✓ depois de recarregar só fecha (aplica de novo apenas se houve alteração depois) e deixa um passo só no Ctrl+Z.
- ✗ depois de recarregar volta o modelo ao que era ANTES do painel abrir (o estado guardado pelo desfazer antes do
  1º Recarregar).
- Aparar/Estender aplica a cada clique: sem botão. O Esboço recarrega sem sair: resolve as relações, as arestas de
  perfil e refaz as chapas e o Furo do esboço (o ✗ do esboço já volta tudo ao que era ao entrar)."""
from __future__ import annotations

from contextlib import contextmanager

from interface.esboco.paineis import acender_recarregar
from nucleo import esboco as S
from nucleo import trelica3d as T3

SEM_RECARREGAR = {"aparar"}          # ferramentas que já aplicam a cada clique (nada a recarregar)
PAINEIS = ("plano", "solda", "chapa", "membro", "esboco")


@contextmanager
def sem_desenhar(j):
    """Enquanto dura, j.desenhar() não faz nada (o chamador desenha UMA vez no fim): cada campo preenchido ao abrir uma
    feature redesenhava a vista inteira (14× no andaime de 6 900 barras: 9 s para abrir o painel, 18/dez)."""
    proprio = j.__dict__.get("desenhar")                    # (testes podem ter trocado o método)
    j.desenhar = lambda *a, **k: None
    try:
        yield
    finally:
        if proprio is None:
            del j.desenhar
        else:
            j.desenhar = proprio


class RecarregarMixin:
    """Recarregar dos PropertyManagers. (parte de ControleEsboco; primeiro na MRO — os métodos repassam com super())."""

    _rb: dict | None = None
    _rb_ocupado = False
    _rb_fechado: dict = {}

    # ---- estado ---------------------------------------------------------------------------------------------------
    def _rb_est(self, p: str) -> dict:
        if self._rb is None:
            self._rb = {}
        return self._rb.setdefault(p, {"sujo": False, "n": 0, "base": None})

    def painel_aberto(self) -> str | None:
        """Painel com ✓/✗ que está na frente (o Plano pode abrir por cima do esboço)."""
        if self.criando_plano:
            return "plano"
        if self.ferr_solda is not None:
            return "solda"
        if self.chapa_pm:
            return "chapa"
        if self.membro:
            return "membro"
        if self.ativo:
            return "esboco"
        return None

    def pode_recarregar(self, p: str | None = None) -> bool:
        p = p or self.painel_aberto()
        return p is not None and not (p == "solda" and self.ferr_solda in SEM_RECARREGAR)

    def recarregar_aceso(self) -> bool:
        """O botão está aceso (houve alteração desde que o painel abriu ou desde o último Recarregar)."""
        p = self.painel_aberto()
        return self.pode_recarregar(p) and self._rb_est(p)["sujo"]

    def marcar_mudanca(self, *_):
        """Algo mudou no painel aberto: o Recarregar acende."""
        p = self.painel_aberto()
        if self._rb_ocupado or p is None:
            return
        st = self._rb_est(p)
        if not st["sujo"]:
            st["sujo"] = True
            self._rb_mostrar()

    def _rb_zerar(self, p: str):
        """Painel (re)aberto: apagado, sem Recarregar feito (o que foi recarregado antes fica no modelo)."""
        if self._rb_ocupado:
            return
        (self._rb if self._rb is not None else {}).pop(p, None)
        self._rb_mostrar()

    def planos_recarregados(self) -> list[str]:
        """Planos criados pelo Recarregar do PropertyManager Plano aberto (a prévia refaz eles com o mesmo nome)."""
        return list(self._rb_est("plano").get("planos", [])) if self.criando_plano else []

    def _rb_mostrar(self):
        """Botões dos painéis e o ícone do canto da vista acompanham o estado."""
        for p, w in (("solda", "pfs"), ("chapa", "pch"), ("membro", "pmb"), ("plano", "pmp"), ("esboco", "pe")):
            bt = getattr(getattr(self, w, None), "bt_recarregar", None)
            if bt is None:
                continue
            bt.setVisible(p != "solda" or self.ferr_solda not in SEM_RECARREGAR)
            acender_recarregar(bt, self._rb_est(p)["sujo"])
        canto = getattr(self.j, "canto", None)
        if canto is not None and canto.modo is not None and hasattr(canto, "atualizar_recarregar"):
            canto.atualizar_recarregar()

    def ligar_recarregar(self):
        """Liga os sinais de alteração e o botão de cada painel (chamado no fim do __init__ do ControleEsboco)."""
        for w in (self.pfs, self.pch, self.pmb, self.pmp, self.pe):
            w.recarregar.connect(self.recarregar)
        for sinal in (self.pfs.mudou, self.pch.mudou, self.pch.esboco_mudou, self.pmb.perfil_mudou,
                      self.pmb.seletor.mudou, self.pmb.sp_ang.valueChanged, self.pmp.mudou, self.pmp.ck_normal.toggled,
                      self.pmp.e_nome.textChanged, self.pfu.mudou):
            sinal.connect(self.marcar_mudanca)
        self._rb_mostrar()

    # ---- o que conta como alteração (cliques que mudam a seleção, operações no esboço) -------------------------------
    def marco(self):
        super().marco()
        self.marcar_mudanca()

    def clique_solda(self, x, y) -> bool:
        r = super().clique_solda(x, y)
        if r and self.ferr_solda is not None:                    # o Furo troca para o esboço: abre apagado
            self.marcar_mudanca()
        return r

    def clique_trelica(self, x, y) -> bool:
        r = super().clique_trelica(x, y)
        if r:
            self.marcar_mudanca()
        return r

    def clique_chapa(self, x, y) -> bool:
        r = super().clique_chapa(x, y)
        if r:
            self.marcar_mudanca()
        return r

    def _membro_sel(self, idx):
        antes = list(self.sel)
        r = super()._membro_sel(idx)
        if self.membro and sorted(set(idx)) != sorted(set(antes)):
            self.marcar_mudanca()
        return r

    # ---- abrir: começa apagado --------------------------------------------------------------------------------------
    def iniciar_solda(self, modo: str) -> bool:
        r = super().iniciar_solda(modo)
        self._rb_zerar("solda")
        return r

    def _editar_feature(self, t: dict) -> bool:
        with sem_desenhar(self.j):                              # campos preenchidos um a um: vista desenhada 1×
            r = super()._editar_feature(t)
        self._rb_zerar("solda")
        self.j.desenhar()
        return r

    def editar_acessorio(self, nome: str) -> bool:
        r = super().editar_acessorio(nome)
        self._rb_zerar("solda")
        return r

    def abrir_chapa(self, esboco: str | None = None, editar: str | None = None, barras=None, **kw) -> bool:
        r = super().abrir_chapa(esboco, editar, barras, **kw)
        self._rb_zerar("chapa")
        return r

    def abrir_membro(self, perfil: str | None = None, modo: str | None = None, **kw):
        r = super().abrir_membro(perfil, modo, **kw)
        self._rb_zerar("membro")
        return r

    def editar_membro(self, secao: str, cardinal: int = 10, ang: float = 0.0):
        r = super().editar_membro(secao, cardinal, ang)
        self._rb_zerar("membro")
        return r

    def abrir_plano_pm(self, ref: dict | None = None):
        r = super().abrir_plano_pm(ref)
        self._rb_zerar("plano")
        return r

    def entrar(self, plano: str | None = None, ferramenta: str = "linha", esboco: str | None = None):
        r = super().entrar(plano, ferramenta, esboco)
        self._rb_zerar("esboco")
        return r

    def _comecar_furo(self, estado, d, tipo, prof):
        r = super()._comecar_furo(estado, d, tipo, prof)
        self._rb_zerar("esboco")                                 # Furo aberto no esboço: começa apagado
        return r

    # ---- Recarregar ---------------------------------------------------------------------------------------------------
    def recarregar(self, desenhar: bool = True) -> bool:
        """Botão Recarregar / Ctrl+B: aplica o painel aberto sem fechar. False se não há o que aplicar. A vista é
        desenhada UMA vez no fim (os passos de dentro — campos recarregados, prévia — não redesenham: modelo grande)."""
        from interface.esboco.recarregar_aplicar import APLICAR
        p = self.painel_aberto()
        if not self.pode_recarregar(p):
            if p is None:
                self.j.log("Recarregar (Ctrl+B): nenhum painel aberto.")
            return False
        antes = self.historico[-1] if self.historico else None
        j = self.j
        self._rb_ocupado = True
        reenquadrar = getattr(j, "_sem_camera", False)
        try:
            with sem_desenhar(j):
                ok = APLICAR[p](self)
        finally:
            self._rb_ocupado = False
            j._sem_camera = reenquadrar               # 22/dez: Recarregar mantém a câmera (o modelo mudar de tamanho
            #                                           não reenquadra; quem estava enquadrando continua)
        if not ok:
            return False
        st = self._rb_est(p)
        novo = self.historico[-1] if self.historico and self.historico[-1] is not antes else None
        if st["base"] is None and novo is not None:
            st["base"], st["k"] = novo, len(self.historico) - 1    # o modelo antes do 1º Recarregar (o ✗ volta a ele)
        st["n"] += 1
        st["sujo"] = False
        self._rb_mostrar()
        if desenhar:
            j.desenhar()
        j.log("Recarregado — o painel continua aberto (✓ fecha, ✗ desfaz o que o painel fez).")
        return True

    def _rb_consolidar(self, p: str):
        """✓ depois de recarregar: os passos do Recarregar viram um só no Ctrl+Z."""
        base = self._rb_est(p)["base"]
        k = next((i for i, h in enumerate(self.historico) if h is base), None)
        if k is not None:
            del self.historico[k + 1:]
            getattr(self.j, "_atualizar_desfazer", lambda: None)()
        self._rb_zerar(p)

    def _rb_ok(self, p: str):
        """✓ com Recarregar já feito: aplica de novo só se mudou algo depois, e fecha. None = nada recarregado (o ✓
        segue o caminho de sempre)."""
        st = self._rb_est(p)
        if not st["n"]:
            return None
        if st["sujo"] and not self.recarregar(desenhar=False):
            return False                                          # não deu para aplicar: o painel fica aberto
        self._rb_fechado = dict(st)                               # o que o painel criou (o ✓ devolve)
        self._rb_consolidar(p)
        from interface.esboco.recarregar_aplicar import FECHAR
        FECHAR[p](self)
        return True

    def _rb_reverter(self, p: str) -> bool:
        """✗ depois de recarregar: o modelo volta ao que era antes do 1º Recarregar e os passos dele saem do Ctrl+Z."""
        st = self._rb_est(p)
        base = st["base"]
        if not st["n"] or base is None:
            return False
        k = next((i for i, h in enumerate(self.historico) if h is base), None)
        if k is None:
            if len(self.historico) <= st["k"]:                  # Ctrl+Z já voltou para antes do Recarregar
                self._rb_zerar(p)
                return False
            k = 0                                               # saiu do fim da pilha (> 40 passos): tudo é depois
        del self.historico[k:]
        vars(self.m).update(base)
        getattr(self.j, "_atualizar_desfazer", lambda: None)()
        self._rb_zerar(p)
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        return True

    # ---- ✓ / ✗ ---------------------------------------------------------------------------------------------------------
    def aplicar_solda(self, fechar: bool = True) -> bool:
        if fechar:
            r = self._rb_ok("solda")
            if r is not None:
                return r
        return super().aplicar_solda(fechar)

    def aplicar_chapa(self, fechar: bool = True):
        if fechar:
            r = self._rb_ok("chapa")
            if r is not None:
                return self._rb_fechado.get("chapa") if r else None
        return super().aplicar_chapa(fechar)

    def aplicar_membro(self, fechar: bool = True):
        if fechar:
            r = self._rb_ok("membro")
            if r is not None:
                return r or None
        return super().aplicar_membro(fechar)

    def aplicar_plano_pm(self):
        r = self._rb_ok("plano")
        if r is not None:
            nomes = self._rb_fechado.get("planos", []) if r else []
            return [q for q in self._planos() if q.nome in nomes]
        return super().aplicar_plano_pm()

    def cancelar_pm(self, p: str | None = None):
        """✗ / Esc do painel aberto: desfaz o que o Recarregar aplicou e fecha como sempre."""
        from interface.esboco.recarregar_aplicar import CANCELAR
        p = p or self.painel_aberto()
        if p is None:
            return False
        CANCELAR[p](self)
        return True


def feature_nova(m, antes: set) -> dict | None:
    """Feature (treliça/andaime/pega viga…) que apareceu no esboço depois de aplicar."""
    return next((t for t in T3.lista(S.esboco_do_modelo(m)) if t["nome"] not in antes), None)
