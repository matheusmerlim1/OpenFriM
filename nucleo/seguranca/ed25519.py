"""Verificação de assinatura Ed25519 (RFC 8032) em Python puro — só verificar, nunca assinar.

Por quê em Python puro: o executável sai sem a biblioteca cryptography (ferramentas/gerar_exe.py, −28 MB) e a
conferência do manifesto e da atualização tem de rodar nele. Uma verificação leva poucos milissegundos (inteiros do
Python, coordenadas estendidas). Os testes comparam com a cryptography (testes/test_seguranca_ed25519.py).
Verificação sem o cofator (a mesma da OpenSSL): [S]B = R + [k]A, com S < L e pontos canônicos."""
from __future__ import annotations

import hashlib

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
_RAIZ_M1 = pow(2, (P - 1) // 4, P)                       # √−1 mod P


def _recuperar_x(y: int, sinal: int) -> int | None:
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if x2 == 0:
        return None if sinal else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P:
        x = x * _RAIZ_M1 % P
    if (x * x - x2) % P:
        return None
    if (x & 1) != sinal:
        x = P - x
    return x


_GY = 4 * pow(5, P - 2, P) % P
_GX = _recuperar_x(_GY, 0)
G = (_GX, _GY, 1, _GX * _GY % P)
_NEUTRO = (0, 1, 1, 0)


def _somar(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    pa = (y1 - x1) * (y2 - x2) % P
    pb = (y1 + x1) * (y2 + x2) % P
    pc = 2 * t1 * t2 * D % P
    pd = 2 * z1 * z2 % P
    e, f, g, h = pb - pa, pd - pc, pd + pc, pb + pa
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _multiplicar(s: int, ponto):
    q = _NEUTRO
    while s > 0:
        if s & 1:
            q = _somar(q, ponto)
        ponto = _somar(ponto, ponto)
        s >>= 1
    return q


def _iguais(a, b) -> bool:
    return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


def _descomprimir(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sinal = y >> 255
    y &= (1 << 255) - 1
    x = _recuperar_x(y, sinal)
    return None if x is None else (x, y, 1, x * y % P)


def verificar(chave_publica: bytes, mensagem: bytes, assinatura: bytes) -> bool:
    """True se a assinatura (64 bytes) da mensagem confere com a chave pública (32 bytes). Nunca levanta exceção
    por dado ruim: qualquer coisa fora do formato = False."""
    try:
        chave_publica, assinatura, mensagem = bytes(chave_publica), bytes(assinatura), bytes(mensagem)
    except (TypeError, ValueError):
        return False
    if len(chave_publica) != 32 or len(assinatura) != 64:
        return False
    a = _descomprimir(chave_publica)
    r = _descomprimir(assinatura[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(assinatura[32:], "little")
    if s >= L:
        return False
    k = int.from_bytes(hashlib.sha512(assinatura[:32] + chave_publica + mensagem).digest(), "little") % L
    return _iguais(_multiplicar(s, G), _somar(r, _multiplicar(k, a)))
