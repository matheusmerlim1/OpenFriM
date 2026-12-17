"""Ferramentas do andaime (pega viga, mão francesa, plataforma, envolver objeto) são mixins da mesma classe do esboço:
um método com o mesmo nome em dois deles só pode existir se repassar a vez (super()) quando a ferramenta não é a dele.
Regressão de 17/dez: _feature_previa do pega viga escondia o da mão francesa (prévia da mão francesa vazia)."""
import inspect
import itertools
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from interface.esboco.acoes_envolve import AcoesEnvolveMixin          # noqa: E402
from interface.esboco.acoes_mao import AcoesMaoMixin                  # noqa: E402
from interface.esboco.acoes_pegaviga import AcoesPegaVigaMixin        # noqa: E402
from interface.esboco.acoes_plataforma import AcoesPlataformaMixin    # noqa: E402

MIXINS = (AcoesPegaVigaMixin, AcoesPlataformaMixin, AcoesMaoMixin, AcoesEnvolveMixin)
# de propósito: o da plataforma (antes na MRO) cobre as três formas (Andaime, envolvendo objeto, Plataforma)
PERMITIDOS = {"_forma_trocada"}


def _sem_super(cls) -> set:
    """Métodos definidos na própria classe que não chamam super() (não repassam a vez)."""
    return {n for n, f in vars(cls).items() if inspect.isfunction(f) and "super()" not in inspect.getsource(f)}


def test_metodo_sem_super_nao_repete_entre_ferramentas():
    for a, b in itertools.combinations(MIXINS, 2):
        comum = (_sem_super(a) & set(vars(b)) | _sem_super(b) & set(vars(a))) - PERMITIDOS
        assert not comum, f"{a.__name__} × {b.__name__}: {sorted(comum)} escondem um ao outro (renomear ou usar super())"
