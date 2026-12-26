"""Usuários simulados — roda um roteiro de projeto com um perfil e grava as medições (JSON) e, se pedido, os prints.

    python -P -m testes.usuarios.executar <roteiro> <perfil> [--pasta DIR] [--prints]
    roteiro: galpao | andaime | portico | plataforma | escada | base     perfil: iniciante | sap2000 | andaime | galpao
    (vários: separe por vírgula; 'todos' = todos)

Prints: rode com a plataforma nativa (QT_QPA_PLATFORM=windows): a janela fica fora da tela e os diálogos com
WA_DontShowOnScreen (a plataforma offscreen desenha fonte e abas errado). Sem --pasta, a saída vai para a pasta da
variável OPENFRIM_USIM (ou ./usim_saida). Nada sai da máquina."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path


def preparar_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if "OPENFRIM_CONFIG" not in os.environ:                 # apagada no fim do processo (temporarias: atexit)
        from testes.usuarios.temporarias import nova
        os.environ["OPENFRIM_CONFIG"] = str(nova("usim_") / "cfg.ini")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog, QMenu, QWidget
    app = QApplication.instance() or QApplication(sys.argv[:1])
    from interface import coletor_tela
    coletor_tela.instalar(app)                              # como o programa (interface/app.py main; r36)
    if os.environ["QT_QPA_PLATFORM"] != "offscreen":            # nativa: nada aparece na tela do usuário
        orig = QWidget.show

        def mostrar(self):
            if self.isWindow() and not getattr(self, "_usim_janela", False):
                self.setAttribute(Qt.WA_DontShowOnScreen, True)
            return orig(self)
        QDialog.show = mostrar
        QMenu.show = mostrar
        from interface.app import aplicar_estilo
        aplicar_estilo(app)
    return app


def nova_janela(largura: int = 1500, altura: int = 900, pasta_projeto=None):
    """Janela do programa fora da tela com um projeto novo: em `pasta_projeto` (fica: relatório, modelo) ou numa
    pasta temporária usim_proj_ (apagada por temporarias.limpar())."""
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    j._usim_janela = True
    from PySide6.QtCore import Qt
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        j.setAttribute(Qt.WA_DontShowOnScreen, True)         # nunca aparece na tela do usuário (o grab desenha)
    j.resize(largura, altura)
    j.show()
    from testes.usuarios.temporarias import nova
    if pasta_projeto is not None:
        Path(pasta_projeto).mkdir(parents=True, exist_ok=True)
        pasta_projeto = tempfile.mkdtemp(prefix="projeto_", dir=pasta_projeto)
    j._carregar(Projeto.novo(str(pasta_projeto or nova("usim_proj_"))))
    j.activateWindow()
    try:
        j._tamanhos_docks()
    except AttributeError:
        pass
    for _ in range(4):
        QApplicationProc()
    from testes.usuarios.vista import ajustar_vista
    ajustar_vista(j)
    return j


def QApplicationProc():
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()


def roteiros() -> dict:
    from testes.usuarios import roteiro_andaime, roteiro_galpao, roteiro_portico
    return {"galpao": roteiro_galpao.rodar, "andaime": roteiro_andaime.rodar, "portico": roteiro_portico.rodar}


def rodar(roteiro: str, perfil: str, pasta=None, prints: bool = False) -> dict:
    """Roda um roteiro com um perfil; devolve o dicionário gravado (passos, achados, resumo)."""
    from testes.usuarios.motor import NaoAchou, Usuario
    from testes.usuarios.perfis import PERFIS
    app = preparar_app()
    sub = Path(pasta) / f"{roteiro}_{perfil}" if pasta else None
    j = nova_janela(pasta_projeto=sub)                        # com --pasta o projeto (e o relatório) fica nela
    u = Usuario(j, PERFIS[perfil], roteiro, pasta=sub, prints=prints)
    from testes.usuarios import vista as V
    V.ATUAL["u"] = u
    from testes.usuarios import temporarias
    V.instalar_arquivos(sub / "arquivos" if sub is not None else temporarias.nova("usim_arq_"))  # com --pasta: ficam
    ganchos = sys.excepthook

    def excecao(tipo, valor, tb):                        # erro dentro de um slot do Qt: o programa seguiu, mas falhou
        u.achado("excecao_programa", f"{tipo.__name__}: {valor}",
                 local=" < ".join(f"{f.filename.split(os.sep)[-1]}:{f.lineno}"
                                  for f in reversed(traceback.extract_tb(tb)[-3:])))
    sys.excepthook = excecao
    t0 = time.perf_counter()
    erro = ""
    try:
        roteiros()[roteiro](u)
    except NaoAchou as e:
        erro = f"beco sem saída: não achou '{e}'"
        u.achado("beco_sem_saida", erro)
    except Exception:
        erro = traceback.format_exc()[-1500:]
        u.achado("roteiro_quebrou", erro.splitlines()[-1] if erro else "")
    sys.excepthook = ganchos
    if sub is not None and not erro:                          # o modelo do projeto, para comparar com o SAP2000
        from testes.usuarios.sap_comparar import exportar
        try:
            exportar(u, sub)
        except Exception as e:
            u.achado("exportar_falhou", f"{type(e).__name__}: {e}")
    if prints and sub is not None:
        u.foto("999_fim")
    dados = {"roteiro": roteiro, "perfil": perfil, "perfil_nome": u.perfil.nome, "erro": erro,
             "t_total_s": round(time.perf_counter() - t0, 1), "etapas": u.etapas, "passos": u.passos,
             "achados": u.achados, "resumo": u.resumo()}
    if sub is not None:
        sub.mkdir(parents=True, exist_ok=True)
        (sub / "medicoes.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str),
                                           encoding="utf-8")
    j.modificado = False
    j.close()
    j.deleteLater()
    QApplicationProc()
    temporarias.limpar()                                      # projeto, arquivos sem --pasta, cópia do SAP2000
    from interface import coletor_tela
    coletor_tela.soltar(app)                                  # a suíte segue com o coletor automático
    return dados


def main(argv=None):
    import faulthandler
    faulthandler.enable()
    limite = float(os.environ.get("USIM_LIMITE_S", "240"))   # por roteiro × perfil; travou: mostra onde e sai
    # USIM_LIMITE_SAIR=0: só mostra (r36: sair pelo faulthandler num travamento com a vista nativa prendia o
    # processo no ExitProcess, no driver de vídeo, sem como matar — quem roda mata de fora, TerminateProcess)
    sair = os.environ.get("USIM_LIMITE_SAIR", "1") != "0"
    a = list(argv if argv is not None else sys.argv[1:])
    prints = "--prints" in a
    pasta = os.environ.get("OPENFRIM_USIM", "usim_saida")
    if "--pasta" in a:
        pasta = a[a.index("--pasta") + 1]
    pos = [x for x in a if not x.startswith("--") and x != pasta]
    from testes.usuarios.perfis import PERFIS
    from testes.usuarios.temporarias import limpar_antigas
    limpar_antigas()                                      # r43: as de baterias mortas (processo dono não existe)
    rs = list(roteiros()) if pos[0] == "todos" else pos[0].split(",")
    ps = list(PERFIS) if len(pos) < 2 or pos[1] == "todos" else pos[1].split(",")
    for r in rs:
        for p in ps:
            faulthandler.dump_traceback_later(limite, exit=sair)
            d = rodar(r, p, pasta, prints)
            faulthandler.cancel_dump_traceback_later()
            s = d["resumo"]
            print(f"{r:9s} {p:10s} passos={s['passos']:3d} cliques={s['cliques']:3d} teclas={s['teclas']:4d} "
                  f"saltos={s['ordem']['saltos_cima_esq']:2d} achados={len(d['achados']):2d} "
                  f"{'ERRO: ' + d['erro'].splitlines()[-1][:90] if d['erro'] else 'ok'}", flush=True)


if __name__ == "__main__":
    main()
