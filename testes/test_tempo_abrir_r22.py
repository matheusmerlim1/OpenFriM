"""Tempo de abrir r22: nucleo.atualizacao (importado ao abrir a janela) não carrega mais o urllib.request (com ele
vinham http.client e email: ~6 ms de import a cada abertura); ele só entra ao baixar do GitHub."""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_atualizacao_sem_urllib_request_ao_importar():
    r = subprocess.run([sys.executable, "-c", "import sys; import nucleo.atualizacao; "
                        "print('urllib.request' in sys.modules, 'http.client' in sys.modules)"],
                       cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["False", "False"]


def test_baixar_json_carrega_o_urllib_na_hora():
    import json

    from nucleo import atualizacao as A

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"sha": "abc"}).encode()

    pedidos = []
    assert A._baixar_json("https://api.github.com/x", lambda req, timeout: pedidos.append(req) or Resp()) == \
        {"sha": "abc"}
    assert pedidos[0].full_url == "https://api.github.com/x" and pedidos[0].get_header("User-agent") == "OpenFriM"
