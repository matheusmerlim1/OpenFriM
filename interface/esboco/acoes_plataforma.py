"""Plataforma sobre esboço na vista (pedido de 17/dez): botão "Plataforma" da aba 3 — e a opção "Forma: Plataforma
sobre esboço" do botão Andaime (a mesma ferramenta: trocar a forma troca o painel). Clique numa linha de um contorno
FECHADO do esboço (qualquer polígono; ou 2 a 4 linhas de um retângulo, uma a uma) → PropertyManager com altura,
níveis, vãos dos montantes (longarinas e travessas), direção das longarinas, travessas por espaçamento ou quantidade,
pontas sobrando, guarda-corpo (alturas), diagonais, pé, tubo e apoio. A prévia (verde) acompanha cada valor; ✓ cria a
feature (nucleo/trelica3d.py, tipo "plataforma" — nucleo/andaime_plataforma.py) com os tubos afastados e as
abraçadeiras do andaime. Clicar num tubo dela abre a feature para editar (editando: marca o tubo, Delete tira).

Mixin colocado ANTES de AcoesEnvolveMixin em ControleEsboco: com a ferramenta "plataforma" responde aqui; nas outras
passa adiante (super). A troca de forma (Retângulo / Em volta de um objeto / Plataforma) fica toda aqui."""
from __future__ import annotations

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import FORMAS, TIPOS
from nucleo import ligar_features as LF
from nucleo import andaime as A
from nucleo import andaime_plataforma as AP
from nucleo import esboco as S
from nucleo import trelica3d as T3

MODO = AP.TIPO
FORMAS[MODO] = "Plataforma sobre esboço (contorno fechado)"
FERRAMENTA = {"grade": "andaime", "envolve": "envolve", MODO: MODO}       # forma → ferramenta (botão)
_MM = (10.0, 1e6, " mm", 1)
_ALT = (0.0, 5000.0, " mm", 1)
GC = ("plat_gc_h", "plat_gc_meio", "plat_rodape")
CAMPOS = [
    ("forma", "Forma", "opcao", MODO, FORMAS),
    ("altura", "Altura da plataforma (acima do esboço)", "num", 2000.0, _MM),
    ("nivel", "Altura máx. de cada nível (abaixo)", "num", T3.PADRAO["nivel"], _MM),
    ("plat_giro", "Direção das longarinas (giro do lado maior)", "num", 0.0, (-180.0, 180.0, " °", 1)),
    ("modo_c", "Montantes ao longo das longarinas", "opcao", "iguais", A.MODOS_VAO),
    ("vao_c", "Vão máx. / distância (longarinas)", "num", 2000.0, _MM),
    ("vaos_c", "Cada vão (longarinas)", "texto", "", "ex.: 2000; 2500 (mm, a partir do 1º canto)"),
    ("modo_l", "Linhas de longarina (montantes na largura)", "opcao", "iguais", A.MODOS_VAO),
    ("vao_l", "Vão máx. / distância (largura)", "num", T3.PADRAO["vao_l"], _MM),
    ("vaos_l", "Cada vão (largura)", "texto", "", "ex.: 1200; 1200 (mm, a partir do 1º canto)"),
    ("plat_modo_t", "Travessas da plataforma", "opcao", "espaco", AP.MODOS_TRAV),
    ("plat_esp_t", "Espaçamento máx. das travessas", "num", AP.PADRAO["plat_esp_t"], _MM),
    ("plat_n_t", "Travessas intermediárias por vão", "num", AP.PADRAO["plat_n_t"], (0.0, 20.0, "", 0)),
    ("plat_ponta", "Pontas das travessas além do lado", "num", AP.PADRAO["plat_ponta"], (0.0, 1000.0, " mm", 1)),
    ("plat_gc", "Guarda-corpo", "opcao", "com", AP.GUARDA),
    ("plat_gc_h", "Corrimão acima do piso", "num", AP.PADRAO["plat_gc_h"], _ALT),
    ("plat_gc_meio", "Travessão intermediário (0 = sem)", "num", AP.PADRAO["plat_gc_meio"], _ALT),
    ("plat_rodape", "Rodapé em tubo (0 = sem)", "num", AP.PADRAO["plat_rodape"], _ALT),
    ("diagonais", "Diagonais nas faces externas", "opcao", "zigue", A.DIAGONAIS),
    ("base", "Pé", "opcao", True, {True: "Longarinas e travessas no pé", False: "Pé livre"}),
    ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
    ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
    ("apoio", "Apoio dos montantes", "opcao", "rotula", T3.APOIOS_BASE),
    ("rotuladas", "Ligações", "opcao", True, {True: "Braçadeiras rotuladas (montante contínuo)", False: "Tudo rígido"}),
    ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES),
    ("afastados", "Tubos", "opcao", True, {True: "Afastados, com abraçadeira (como na obra)",
                                          False: "No mesmo nó (eixos se cruzam)"})]
CONF_PLATAFORMA = {MODO: ("Plataforma", "Clique numa linha de um contorno FECHADO do esboço (qualquer polígono) — ou "
                          "escolha 2 a 4 linhas de um retângulo, uma a uma. Ajuste altura, vãos, travessas e "
                          "guarda-corpo: a prévia acompanha; ✓ cria com as abraçadeiras. Depois: Ajustar/Remover/"
                          "Incluir tubo.", CAMPOS)}
CONF.update(CONF_PLATAFORMA)
TIPOS[MODO] = AP.TIPO                         # clicar num tubo da feature (em qualquer ferramenta) abre ela aqui


class AcoesPlataformaMixin:
    """Plataforma sobre esboço. (parte de ControleEsboco, antes de AcoesEnvolveMixin)."""

    def _carregar_trelica(self, modo: str):
        if modo != MODO:
            return super()._carregar_trelica(modo)
        titulo, ajuda, campos = CONF_PLATAFORMA[MODO]
        self.pfs.carregar(titulo, ajuda, campos)
        from interface.esboco.cotas_plataforma import registrar
        registrar(self)                                    # foco num campo de medida: cota na vista
        self.campos_trelica()

    def _forma_trocada(self) -> bool:
        """"Forma" diferente da ferramenta aberta (Andaime, envolvendo objeto ou Plataforma) → troca o painel, depois
        do sinal do combo. Editando uma feature a forma fica a dela."""
        w = self.pfs.campos.get("forma") if self.ferr_solda in FERRAMENTA.values() else None
        if w is None:
            return False
        alvo = next(k for k, v in FERRAMENTA.items() if v == self.ferr_solda)
        if w.currentData() == alvo:
            return False
        if self._fs.get("editar"):
            w.blockSignals(True)
            w.setCurrentIndex(max(0, w.findData(alvo)))
            w.blockSignals(False)
            return False
        from PySide6.QtCore import QTimer
        novo = FERRAMENTA.get(w.currentData(), "andaime")
        QTimer.singleShot(0, self, lambda: self.ferr_solda in FERRAMENTA.values() and self.iniciar_solda(novo))
        return True

    def campos_trelica(self):
        """Espaçamento OU quantidade de travessas; alturas do guarda-corpo só com ele; texto com o resumo."""
        if self.ferr_solda != MODO:
            return super().campos_trelica()
        if self._forma_trocada():
            return None
        super().campos_trelica()                              # "Cada vão" × vão máximo (andaime)
        cs, v = self.pfs.campos, self.pfs.valores()
        qtd = v["plat_modo_t"] == "quantidade"
        cs["plat_esp_t"].setEnabled(not qtd)
        cs["plat_n_t"].setEnabled(qtd)
        for k in GC:
            cs[k].setEnabled(v["plat_gc"] == "com")
        self.pfs.definir_sel(self.texto_plataforma())

    def texto_plataforma(self) -> str:
        """O que foi escolhido + o que vai ser criado (tubos por papel, área da planta, altura)."""
        fs = self._fs
        if fs.get("editar"):
            sel = f"Editando {fs['editar']}"
        elif not fs.get("linhas"):
            return "Clique numa linha do contorno fechado do esboço."
        else:
            sel = f"{len(fs['linhas'])} linha(s) escolhida(s)"
        ls = self.linhas
        por_id = {ln["id"]: k for k, ln in enumerate(ls)}
        ks = [por_id[i] for i in fs.get("linhas", []) if i in por_id]
        try:
            cantos = AP.cantos_da_feature({}, ls, ks)
            segs = self.segmentos_previa()
            n = AP.resumo(segs)
            if not n:
                T3.segmentos(self.m, {**T3.PADRAO, **self._valores(), "tipo": MODO, "linhas": fs["linhas"],
                                      "nome": "prévia"})
        except (ValueError, IndexError) as ex:
            return f"{sel}\n{ex}"
        area = f"{AP.area(cantos):.2f}".replace(".", ",")
        return (f"{sel} — contorno de {len(cantos)} lados, {area} m²\n"
                f"{len(A.pes(segs))} montantes ({n.get('montante', 0)} trechos) · {n.get('longarina', 0)} longarinas · "
                f"{n.get('travessa', 0)} travessas · {n.get('diagonal', 0)} diagonais")

    def clique_trelica(self, x, y) -> bool:
        """Linha do contorno: escolhe (1 = laço fechado; 2 a 4 = retângulo); linha/tubo de uma plataforma: abre para
        editar; editando: clique num tubo dela marca (Delete tira)."""
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
        j, m, fs = self.j, self.m, self._fs
        f = None
        k = self.linha_na_tela(x, y)
        if k is None:
            f = j.entidade_na_tela(x, y, "barras")
            t = T3.da_barra(m, f) if f is not None else None
            if t is not None and fs.get("editar") == t["nome"]:
                return self._marcar_tubo(f)
            if t is not None:
                return self._editar_feature(t)
            j.log("Plataforma: clique numa linha de um contorno fechado do esboço.")
            return False
        lid = self.linhas[k]["id"]
        feita = next((t for t in T3.lista(S.esboco_do_modelo(m)) if t["tipo"] == MODO and lid in t["linhas"]), None)
        if feita is not None:
            return self._editar_feature(feita)
        ids = [] if fs.get("editar") else list(fs.get("linhas", []))
        ids.remove(lid) if lid in ids else ids.append(lid)
        self._fs = {"linhas": ids[-4:]}
        self._fs_pts = self._pts_trelica()
        self.campos_trelica()
        j.desenhar()
        return True

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) a plataforma."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        from nucleo.ligar_tubos import eh_ligacao
        j, m, fs = self.j, self.m, self._fs
        if not fs.get("linhas"):
            j.log("Plataforma: clique antes numa linha do contorno fechado do esboço (Esc cancela).")
            return False
        v = self._valores()
        v["plat_n_t"] = int(v["plat_n_t"])
        j.marco()
        try:
            t = T3.editar(m, fs["editar"], **v) if fs.get("editar") else T3.nova(m, MODO, fs["linhas"], **v)
        except ValueError as ex:
            j.log(f"Plataforma: {ex}.")
            return False
        n_abr = sum(1 for f in t["barras"] if f in m.barras and eh_ligacao(m, f))
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s), {n_abr} abraçadeira(s) — piso a {t['altura']:g} mm, tubo "
              f"Ø{t['diametro']:g} × {t['parede']:g} mm.")
        return True
