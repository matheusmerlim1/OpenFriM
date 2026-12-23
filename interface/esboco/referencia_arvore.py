"""Clique num item da árvore flutuante com um PropertyManager aberto = usar o item como referência, como o SOLIDWORKS
faz no flyout FeatureManager: Plano (referências do plano), Chapa e Corte (o esboço do "De"), Membro estrutural
(linhas do esboço), editando um esboço (linha do próprio esboço = seleciona; linha de outro esboço ou perfil = converte
como linha de construção, para cotar e relacionar) e PM de cargas/fixação (barras do perfil)."""
from __future__ import annotations

from nucleo import esboco as S


class ReferenciaArvoreMixin:
    """Referências vindas da árvore. (parte de ControleEsboco)."""

    def _idx_linha(self, lid) -> int | None:
        return next((k for k, ln in enumerate(self.linhas) if ln["id"] == lid), None)

    def _linhas_do_esboco(self, nome) -> list[int]:
        return [k for k, ln in enumerate(self.linhas) if ln.get("esboco") == nome]

    def _barras_do_membro(self, ch) -> list[int]:
        from nucleo.arvore_modelo import grupos_membros
        return list(grupos_membros(self.m).get(tuple(ch[1:]), []))

    def referencia_da_arvore(self, ch) -> str | None:
        """Aplica o item ch como referência no PM aberto; devolve o que foi feito (texto) ou None."""
        if not ch or not getattr(self.j, "proj", None):
            return None
        t = ch[0]
        if self.criando_plano and t in ("plano", "linha"):
            ref = {"tipo": "plano", "nome": ch[1]} if t == "plano" else {"tipo": "linha", "id": ch[2]}
            self.referencia_plano_pm(ref)
            return "plano"
        esboco = ch[1] if t == "esboco" else ch[1] if t in ("linha", "arco") else None
        if self.chapa_pm and esboco:
            return "chapa" if self.pch.escolher_esboco(esboco) else None
        if self.ferr_solda == "corte" and esboco and "esboco" in self.pfs.campos:
            self.pfs.definir("esboco", esboco)
            return "corte"
        if self.membro:
            idx = [self._idx_linha(ch[2])] if t == "linha" else self._linhas_do_esboco(esboco) if t == "esboco" else []
            idx = [k for k in idx if k is not None]
            if idx:
                novo = sorted(set(self.sel) ^ set(idx)) if t == "linha" else sorted(set(self.sel) | set(idx))
                self._membro_sel(novo)
                return "membro"
            return None
        if self.ativo:
            return self._referencia_no_esboco(ch)
        if self.j.pm_ativo and t == "membro" and self.j.pm.alvo == "barras":
            for f in self._barras_do_membro(ch):
                if f not in self.j.pm.sel:
                    self.j.pm.alternar(f)
            return "pm"
        return None

    def _referencia_no_esboco(self, ch) -> str | None:
        """Editando um esboço: linha dele → seleciona; linha de outro esboço / perfil → converte (construção)."""
        from nucleo.geo_esboco.transformar import alternar_construcao, converter_entidades
        t = ch[0]
        if t == "linha":
            k = self._idx_linha(ch[2])
            if k is None:
                return None
            if self._meu(self.linhas[k]):
                self.selecionar(sorted(set(self.sel) | {k}))
                return "selecionou"
            barras, linhas = [], [k]
        elif t == "membro":                                          # perfil: as arestas dele viram referência
            return "arestas" if self.acao_arestas(self._barras_do_membro(ch)) else None
        else:
            return None
        if self.modo3d or self.plano is None:
            return None

        def conv():
            from nucleo.esboco_modelo.regenerar import converter
            refs = converter(self.m, self.plano, linhas, self.esboco_nome) if linhas else \
                converter_entidades(self.m, self.plano, barras=barras)    # linha: presa à origem (23/dez)
            alternar_construcao(self.m, refs, True)                 # referência: não vira membro
            e = S.esboco_do_modelo(self.m)
            for r in refs:
                ln = next(x for x in e["linhas"] if f"L{x['id']}" == r)
                if self.esboco_nome:
                    ln["esboco"] = self.esboco_nome
            return refs
        novas = self._acao("Referência da árvore", conv)
        return "converteu" if novas else None

    def acao_arestas(self, barras=None) -> list[str]:
        """Botão "Arestas dos perfis" (ou perfil clicado na árvore flutuante): as faces dos perfis paralelos ao plano
        do esboço (até 1 m dele) viram linhas de referência no esboço aberto."""
        from nucleo import arestas_perfil as AP
        if not self.ativo or self.modo3d or self.plano is None:
            return []
        p = self.plano
        if barras is None:
            barras = [f for f, b in self.m.barras.items()
                      if abs(p.distancia(self.m.juntas[b["i"]])) <= 1000.0 and AP.paralela(self.m, f, p)]
        novas = self._acao("Arestas dos perfis", lambda: AP.criar(self.m, p, self.esboco_nome, barras)) or []
        if not novas:
            self.j.log("Arestas dos perfis: nenhum perfil paralelo a este plano (ou já estão no esboço).")
        return novas
