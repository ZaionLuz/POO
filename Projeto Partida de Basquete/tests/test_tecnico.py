import pytest
from tecnico import Tecnico
from armador import Armador
from ala import Ala
from pivo import Pivo


def montar_time():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Ala("Tatum", 0))

    return t


def test_adicionar_jogador():
    t = Tecnico("Kerr")
    t.adicionar_jogador(Armador("Curry", 30))

    assert len(t.listar_jogadores()) == 1


def test_limite_5_jogadores():
    t = Tecnico("Kerr")

    for i in range(5):
        t.adicionar_jogador(Armador(f"J{i}", i))

    with pytest.raises(ValueError):
        t.adicionar_jogador(Armador("Extra", 99))


def test_time_valido():
    t = montar_time()
    assert t.validar_time() is True


def test_time_invalido():
    t = Tecnico("Kerr")
    t.adicionar_jogador(Armador("Curry", 30))

    with pytest.raises(ValueError):
        t.validar_time()