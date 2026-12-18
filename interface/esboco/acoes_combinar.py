"""Combinar em treliça (pedido de 18/dez): botão da aba 3 Treliça e pau de carga, botão direito sobre um perfil na
vista e sobre vários membros marcados na árvore. Abre o PAINEL DA TRELIÇA (os mesmos campos: perfil, orientação,
ponto no nó e excentricidade por função, passo, faces, desenho das diagonais, planta, pontas…) já preenchido com o
que foi reconhecido nas barras escolhidas (nucleo/trelica_combinar.py), com a prévia da treliça sobre as barras
originais (marcadas). Clique numa barra = põe/tira da escolha (reconhece de novo). ✓ ou Recarregar: as barras viram
a feature Treliça-N, editável e regenerável como a criada no programa; Ctrl+Z desfaz tudo. Se as barras não formam
uma treliça regular, o painel diz por quê e o ✓ não cria nada.

Mixin antes de AcoesTrelicaMixin em ControleEsboco: com a ferramenta "combinar" responde aqui, nas outras passa
adiante (super)."""
from __future__ import annotations

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import CONF_TRELICA
from nucleo import trelica3d as T3
from nucleo import trelica_combinar as C

MODO = "combinar"
CONF[MODO] = ("Combinar em treliça", "Clique nas barras que formam a treliça (clique de novo tira) — ou escolha antes "
              "os membros na árvore (Shift/Ctrl). O programa reconhece banzos, montantes, diagonais, passo e perfis; "
              "confira os valores e a prévia e ✓: as barras viram uma Treliça editável (Ctrl+Z desfaz).",
              CONF_TRELICA["trelica"][2])
CONF_TRELICA[MODO] = CONF[MODO]                # o mesmo PropertyManager da Treliça (acoes_trelica._carregar_trelica)


class AcoesCombinarMixin:
    """Combinar barras soltas numa feature Treliça. (parte de ControleEsboco, antes de AcoesTrelicaMixin)."""

    def iniciar_combinar(self, barras=None) -> bool:
        """Abre o painel com as barras dadas (seleção da árvore/vista) já reconhecidas."""
        self.iniciar_solda(MODO)
        fs = [f for f in (barras or []) if f in self.m.barras and T3.da_barra(self.m, f) is None]
        self._fs = {"barras": fs}
        self._reconhecer_combinar()
        return True

    def _reconhecer_combinar(self) -> dict | None:
        """Reconhece a treliça nas barras escolhidas e preenche o painel (ou diz por que não é treliça)."""
        fs, m = self._fs, self.m
        bs = [f for f in fs.get("barras", []) if f in m.barras]
        fs.pop("reconhecida", None)
        self._fs_pts = self._pts_trelica()
        if not bs:
            self.pfs.definir_sel("— clique nas barras da treliça")
            self.j.desenhar()
            return None
        try:
            r = C.reconhecer(m, bs)
        except ValueError as ex:
            self.pfs.definir_sel(f"{len(bs)} barra(s) — não é uma treliça regular: {ex}.")
            self.j.log(f"Combinar em treliça: {ex}.")
            self.j.desenhar()
            return None
        fs["reconhecida"] = r
        for k, v in r["par"].items():
            if k in self.pfs.campos:
                self.pfs.definir(k, v)
        self.campos_trelica()
        aviso = (" Atenção: " + "; ".join(r["avisos"]) + ".") if r["avisos"] else ""
        self.pfs.definir_sel(f"{len(bs)} barra(s): {r['resumo']}.{aviso}")
        self.j.log(f"Combinar em treliça: {r['resumo']}.{aviso}")
        self.j.desenhar()
        return r

    def clique_trelica(self, x, y) -> bool:
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
        f = self.j.entidade_na_tela(x, y, "barras")
        if f is None:
            self.j.log("Combinar em treliça: clique nas barras (perfis) da treliça.")
            return False
        t = T3.da_barra(self.m, f)
        if t is not None:
            self.j.log(f"Combinar em treliça: a barra {f} já é de {t['nome']}.")
            return False
        bs = self._fs.setdefault("barras", [])
        bs.remove(f) if f in bs else bs.append(f)
        self._reconhecer_combinar()
        return True

    def segmentos_previa(self) -> list:
        if self.ferr_solda != MODO:
            return super().segmentos_previa()
        r = self._fs.get("reconhecida")
        if not r:
            return []
        try:
            return C.R.gerar(r["a"], r["b"], {**T3.PADRAO, **self._valores()})
        except ValueError:
            return []

    def aplicar_trelica(self) -> bool:
        """✓: as barras escolhidas viram a feature Treliça com os valores do painel."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        j, m, fs = self.j, self.m, self._fs
        r = fs.get("reconhecida")
        if not r:
            j.log("Combinar em treliça: as barras escolhidas não formam uma treliça regular — nada foi criado.")
            return False
        j.marco()
        try:
            t = C.combinar(m, fs["barras"], {**r["par"], **self._valores()}, r["a"], r["b"])
        except ValueError as ex:
            j.log(f"Combinar em treliça: {ex}.")
            return False
        perdidas = t.get("_perdidas") or 0
        j.log(f"{t['nome']}: {len(fs['barras'])} barra(s) combinadas numa treliça ({len(t['barras'])} barra(s), "
              f"banzos {t['p_banzo']}, diagonais {t['p_diagonal']}) — editável no painel da Treliça; Ctrl+Z desfaz."
              + (f" Atenção: {perdidas} carga(s)/apoio(s) sem lugar na treliça nova." if perdidas else ""))
        self._fs = {"editar": t["nome"], "linhas": list(t["linhas"])}
        return True


def barras_ligadas(m, f: int) -> list[int]:
    """Barras ligadas à barra f por nós (fora de features) — a escolha inicial do botão direito na vista."""
    livres = {g for g in m.barras if T3.da_barra(m, g) is None}
    por_no: dict = {}
    for g in livres:
        for k in ("i", "j"):
            por_no.setdefault(m.barras[g][k], []).append(g)
    feitas, pilha = {f}, [f]
    while pilha:
        g = pilha.pop()
        for k in ("i", "j"):
            for h in por_no.get(m.barras[g][k], []):
                if h not in feitas:
                    feitas.add(h)
                    pilha.append(h)
    return sorted(feitas) if f in livres else []
