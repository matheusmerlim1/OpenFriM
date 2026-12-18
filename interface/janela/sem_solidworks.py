"""Abrir .SLDPRT/.SLDASM: pelo SOLIDWORKS (nucleo.sw_com/sw_montagem) ou, sem ele, lendo o próprio arquivo
(nucleo.sldprt: geometria Parasolid, lista de corte); os dois caminhos terminam em _sw_lido (montagem do modelo,
ligar os tubos do andaime, tabelas e desenho).

Barra de progresso na barra de estado (pedido de 16/dez, interface/barra_progresso.py): a leitura roda em outra
thread e pode ser cancelada (✗ ou Esc); montagem, ligar tubos, tabelas e desenho rodam na tela, com a barra
redesenhada a cada passo, mas sem cancelar (o modelo ficaria pela metade). A barra some no fim e em caso de erro."""
import os
import traceback
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from nucleo import registro_erros as R

# faixas da abertura (fração da barra): leitura, montagem do modelo, ligar tubos, tabelas e desenho até 1
LEITURA, MONTAGEM, LIGAR, TABELAS = (0.0, 0.40), (0.40, 0.75), (0.75, 0.92), (0.92, 0.96)


class SemSolidworksMixin:
    """Abrir do SOLIDWORKS (com ou sem ele instalado), com barra de progresso."""

    # ---- barra de progresso ----------------------------------------------------------------------------------
    def _progresso(self):
        if getattr(self, "_prog", None) is None:
            from interface.barra_progresso import Progresso, SemBarra
            self._prog = Progresso(self) if hasattr(self, "statusBar") else SemBarra()   # sem janela: não mostra
        return self._prog

    def _fim_progresso(self):
        if getattr(self, "_prog", None) is not None:
            self._prog.fim()

    def _ler_com_progresso(self, func, arq, *args):
        """Na thread de leitura: func(arq, …, progresso=…); cancelado → None (sem caixa de erro)."""
        from interface.barra_progresso import Cancelado
        try:
            return func(arq, *args, progresso=self._prog.trecho(*LEITURA))
        except Cancelado:
            return None

    # ---- abrir -----------------------------------------------------------------------------------------------
    def importar_sw(self, arq: str | None = None, novo: bool = False, dados: dict | None = None, tol: float = 1.0,
                    vertical: str | None = None):
        """Peça soldada do SOLIDWORKS → barras com o perfil, o material, o ângulo e o ponto de inserção de cada
        membro estrutural (nucleo.sw_com lê pelo SOLIDWORKS; nucleo.leitor_sw converte). novo: modelo novo (Abrir);
        senão, entra no modelo aberto (como o IGES). dados: já lidos (sem SOLIDWORKS — testes)."""
        from nucleo import sw_com
        if arq is None and dados is None:
            arq, _ = QFileDialog.getOpenFileName(self, "Peça soldada do SOLIDWORKS (membros estruturais)",
                                                 self.cfg.value("pasta", ""), "Peça ou montagem do SOLIDWORKS (*.sldprt *.sldasm)")
            if not arq:
                return None
        self._sw_novo, self._sw_arq, self._sw_tol = novo, arq, tol
        self._sw_vy = self._vertical_y(vertical, dados is None)
        if dados is not None:
            self._progresso().iniciar("Montando o modelo")
            return self._sw_lido(dados)
        nome = Path(arq).name
        self._progresso().iniciar(f"Lendo {nome}")
        if not sw_com.disponivel():                            # sem SOLIDWORKS: lê o próprio arquivo (16/dez)
            return self.ler_sem_solidworks(arq)
        self.cfg.setValue("pasta", str(Path(arq).parent))
        pid = int(os.environ["OPENFRIM_SW_PID"]) if os.environ.get("OPENFRIM_SW_PID") else None
        self.log(f"Lendo {nome} pelo SOLIDWORKS (só leitura; a peça não é alterada)…")
        if str(arq).lower().endswith(".sldasm"):               # montagem: todas as peças soldadas ativas
            from nucleo import sw_montagem
            self._em_segundo_plano(sw_montagem.ler_montagem, self._sw_lido, arq, pid)
        else:
            self._em_segundo_plano(sw_com.ler_peca, self._sw_lido, arq, pid)
        return None

    def ler_sem_solidworks(self, arq: str):
        from nucleo.sldprt import sem_sw
        self.cfg.setValue("pasta", str(Path(arq).parent))
        self.log(f"SOLIDWORKS não disponível: lendo {Path(arq).name} direto do arquivo (só leitura)…")
        if not self._progresso().barra.isVisible():
            self._prog.iniciar(f"Lendo {Path(arq).name}")
        self._em_segundo_plano(self._ler_com_progresso, self._lido_sem_solidworks, sem_sw.ler, arq)
        return None

    def _lido_sem_solidworks(self, dados: dict | None):
        if dados is None:                                      # cancelado
            self._fim_progresso()
            self.log("Abertura cancelada.")
            self.statusBar().showMessage("Abertura cancelada.", 10000)
            return None
        for a in dados.get("avisos", []):
            self.log("Aviso (leitura sem SOLIDWORKS): " + a)
        if not dados.get("membros"):
            self._fim_progresso()
            QMessageBox.warning(self, "SOLIDWORKS", "Nenhum membro estrutural lido do arquivo sem o SOLIDWORKS. "
                                "Alternativa: no SOLIDWORKS, Salvar como › IGES com os esboços e use Importar "
                                "linhas IGES.")
            return None
        return self._sw_lido(dados)

    def _sw_lido(self, dados: dict):
        """Dados lidos → modelo; a barra acompanha cada etapa e some no fim ou no erro (erro vai para o registro)."""
        arq = self._sw_arq or dados.get("arquivo", "")
        try:
            return self._montar_sw(dados, arq)
        except Exception as e:  # noqa: BLE001 — a barra não pode ficar presa na tela
            R.anotar("abrir do SOLIDWORKS", str(arq))
            self.log(traceback.format_exc())
            self.log(f"Erro ao montar o modelo de {Path(arq).name}: {e}")
            self.statusBar().showMessage(f"Erro ao abrir {Path(arq).name}: {e}", 30000)
            if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                QMessageBox.warning(self, "SOLIDWORKS", f"Erro ao montar o modelo:\n{e}")
            return None
        finally:
            self._fim_progresso()

    def _montar_sw(self, dados: dict, arq: str):
        from nucleo import leitor_sw
        from nucleo.projeto import Projeto
        prog = self._progresso()
        prog.sem_cancelar()
        dados = self._na_vertical(dados, self._sw_vy)      # Y para cima no documento → Z
        if self._sw_novo or not self.proj:
            proj = Projeto.novo(Path(arq).parent / f"{Path(arq).stem} - opensees" if arq else None)
            if arq:
                proj.arquivo = Path(arq).with_suffix(".$2k")
            self._carregar(proj)
        m = self.proj.sap
        r = leitor_sw.aplicar(m, dados, tol=self._sw_tol, progresso=prog.trecho(*MONTAGEM))
        nm = len(dados.get("membros", []))
        if r.get("chapas") or r.get("pesos"):
            self.log(f"SOLIDWORKS: {len(r['chapas'])} chapa(s) ({', '.join(r['chapas']) or '—'}); "
                     + "; ".join(f"{n or 'corpo'}: peso {P / 1000:.2f} kN no nó {j}" for n, P, j in r["pesos"]))
        self.log(f"SOLIDWORKS {Path(arq).name}: {nm} membro(s) estrutural(is) → {len(r['barras'])} barra(s); "
                 f"perfis {', '.join(r['secoes']) or '—'}; material {', '.join(r['materiais']) or '—'}. Ângulo e "
                 "ponto de inserção de cada barra lidos do sólido.")
        for a in r["avisos"]:
            self.log("Aviso (SOLIDWORKS): " + a)
        so_este = self._sw_novo or len(r["barras"]) == len(m.barras)     # modelo feito só deste documento
        ligar = bool(dados.get("componentes") or any("scaffold" in (mb.get("perfil", "") + mb.get("recurso", "")).lower()
                                                     for mb in dados.get("membros", [])))
        if ligar:                               # andaime: tubos encostados → abraçadeiras; desenha 1 vez só, no fim
            self.ligar_tubos(redesenhar=False, progresso=prog.trecho(*LIGAR))
        from nucleo.esboco_modelo.adotar import adotar
        adotar(m, self._sw_tol)                            # linhas dos membros viram esboço editável (16/dez)
        if so_este:
            self.registrar_origem(arq, "solidworks", dados, {"tol": self._sw_tol, "ligar": ligar, "vertical_y": self._sw_vy})
        if self._sw_novo:
            self.modificado = True
            self._titulo()
            self.log(f"Salvar (Ctrl+S) grava {self.proj.arquivo.name}; a peça do SOLIDWORKS não é alterada.")
        avancar = prog.trecho(TABELAS[0], 1.0)
        avancar(0, 2, "Tabelas e árvore do modelo")
        self.editor.recarregar()
        self._modelo_mudou()
        avancar(1, 2, "Desenhando")
        self.desenhar(resetar_camera=True)
        avancar(2, 2, "Pronto")
        return r

    def ligar_tubos(self, redesenhar: bool = True, progresso=None):
        """Tubos soltos do andaime (lidos do SOLIDWORKS) → nó em cada eixo e barra curta = abraçadeira.
        redesenhar=False: quem chama (abrir do SOLIDWORKS) recarrega e desenha uma vez só no fim."""
        from nucleo import ligar_tubos as LT
        if not self.proj:
            return None
        r = LT.ligar(self.proj.sap, progresso=progresso)
        self.log(f"Andaime: {r['abracadeiras']} abraçadeira(s) entre tubos encostados (eixos a até {LT.FATOR:g} × "
                 f"o Ø médio do par) — {len(r['barras_novas'])} barra(s) curta(s) {LT.SECAO} e "
                 f"{r['coincidentes']} cruzamento(s) no mesmo nó"
                 + (f"; {len(r['isolados'])} tubo(s) sem contato e {len(r['grupos_soltos'])} grupo(s) solto(s) do resto "
                    "(conferir)" if r["isolados"] or r["grupos_soltos"] else ""))
        if not redesenhar:
            return r
        self.editor.recarregar()
        self._modelo_mudou(desenhar=False)
        self.desenhar()
        return r
