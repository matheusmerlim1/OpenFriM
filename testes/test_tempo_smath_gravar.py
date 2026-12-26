"""Tempo r43: o .sm é gravado com o base64 das figuras fora da indentação (nucleo/smath/regioes.gravar_indentado) —
no galpão grande (43 MB de .sm, quase tudo figura) a indentação e a codificação copiavam as figuras ~6 vezes. O
arquivo tem de sair igual, byte a byte, ao da receita de antes: Path.write_text(_indentar(xml), "utf-8-sig")."""
import re
from pathlib import Path

from nucleo.smath import relatorio as SR
from nucleo.smath.regioes import _indentar, gravar_indentado
from testes.test_tempo_smath_figuras import _pngs


def _sem_id(b: bytes) -> bytes:
    return re.sub(rb"<id>[^<]*</id>", b"", b)                # uuid4 novo a cada xml()


def _relatorio(tmp_path, marca=False):
    r = SR.Relatorio("Figuras & <teste>")
    r.texto("antes — com acento: ação\nduas linhas  com  espaços")
    with r.area("Imagens"):
        extra = " @@openfrim-figura-7@@" if marca else ""
        r.imagens([(a, f"vista {k}{extra}") for k, a in enumerate(_pngs(tmp_path, 3))], colunas=2)
    r.texto("depois")
    return r


def test_mesmo_arquivo_que_antes(tmp_path):
    for marca in (False, True):                               # a marca já no texto do usuário: como antes
        r = _relatorio(tmp_path, marca)
        xml = r.xml()
        assert xml.count('encoding="base64"') >= 3
        antes = tmp_path / "antes.sm"
        antes.write_text(_indentar(xml), encoding="utf-8-sig")
        r.salvar(tmp_path / "novo.sm")
        novo = (tmp_path / "novo.sm").read_bytes()
        assert _sem_id(novo) == _sem_id(antes.read_bytes()) and len(novo) > 10000


def test_sem_figura_e_fallback_do_minidom(tmp_path):
    for xml in ('<?xml version="1.0" encoding="utf-8"?>\n<worksheet><a>x</a><b /></worksheet>',
                '<?xml version="1.0"?>\n<worksheet><!-- c --><raw format="png" encoding="base64">QUJD</raw>'
                '</worksheet>'):
        a, b = tmp_path / "a.sm", tmp_path / "b.sm"
        a.write_text(_indentar(xml), encoding="utf-8-sig")
        gravar_indentado(b, xml)
        assert Path(b).read_bytes() == a.read_bytes()
