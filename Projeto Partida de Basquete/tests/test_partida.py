import pytest
from tecnico import Tecnico
from armador import Armador
from ala import Ala
from pivo import Pivo
from partida import Partida


def montar_time():
    t = Tecnico("A")

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Ala("Tatum", 0))

    return t


def test_partida_criacao():
    p = Partida(montar_time(), montar_time())
    assert p is not None


def test_simulacao_nao_quebra():
    p = Partida(montar_time(), montar_time())
    p.simular()

    assert p.placar_a >= 0
    assert p.placar_b >= 0


def test_iniciar_funciona():
    p = Partida(montar_time(), montar_time())
    p.iniciar()

    assert p.placar_a >= 0


def test_time_invalido_bloqueia():
    t1 = Tecnico("A")  # vazio = inválido
    t2 = montar_time()

    p = Partida(t1, t2)

    with pytest.raises(ValueError):
        p.iniciar()