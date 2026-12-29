"""Núcleo (sem interface gráfica): modelo, conversores SAP2000/IGES/SOLIDWORKS, análise, normas e relatórios."""
# erros-45: OpenBLAS com até 8 threads também para quem usa o núcleo sem a interface (scripts, baterias, conferências):
# antes só o programa (opensees_interface/interface.app) e a suíte de testes limitavam — com 20 núcleos o scipy reservava
# ~650 MB na 1ª fatoração (o numpy outro tanto ao carregar) e, no limitador de memória, a verificação do galpão
# esgotava o teto (MemoryError dentro do ThreadPoolExecutor: travava). Só vale se vier antes do 1º numpy/scipy.
from nucleo import blas_threads as _blas

_blas.limitar()
del _blas
