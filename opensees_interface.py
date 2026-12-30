"""Ponto de entrada (executável do PyInstaller ou python -P opensees_interface.py [modelo.$2k])."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    # executável empacotado: um processo trabalhador (flambagem em processos, nucleo/flambagem_processos) roda o
    # trabalho dele e sai aqui, antes de abrir cópia local, janela ou interface
    import multiprocessing
    multiprocessing.freeze_support()
    if "--verificar-integridade" in sys.argv:          # manifesto assinado (nucleo/seguranca/integridade.py)
        from nucleo.seguranca import integridade
        sys.exit(integridade.principal())
    from nucleo import blas_threads
    blas_threads.limitar()      # antes do numpy: OpenBLAS com até 8 threads (~1,3 GB a menos de memória reservada)
    # exe aberto da rede: roda da cópia local (nucleo/copia_local.py) — ANTES de carregar Qt/VTK pela rede
    from nucleo import copia_local
    codigo = copia_local.lancar(sys.argv)
    if codigo is not None:
        sys.exit(codigo)
    # já aberto: o arquivo vai para a janela que existe sem carregar a interface (PyVista/VTK) neste processo
    from interface import instancia
    if instancia.encaminhar_cedo(sys.argv):
        sys.exit(0)
    from interface.app import main
    main()
