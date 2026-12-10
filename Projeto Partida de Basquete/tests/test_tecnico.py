import pytest

from src.tecnico import Tecnico
from src.jogador import Armador
from src.jogador import Ala
from src.jogador import Pivo


def montar_time():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Ala("Tatum", 0))

    return t


def test_criacao_tecnico():
    t = Tecnico("Kerr")

    assert t.get_nome() == "Kerr"
    assert len(t.listar_jogadores()) == 0


def test_adicionar_jogador():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))

    assert len(t.listar_jogadores()) == 1


def test_limite_elenco():
    t = Tecnico("Kerr")

    for i in range(Tecnico.MAX_JOGADORES):
        t.adicionar_jogador(Armador(f"J{i}", i))

    with pytest.raises(ValueError):
        t.adicionar_jogador(Armador("Extra", 99))


def test_time_valido():
    t = montar_time()

    assert t.validar_time() is True


def test_time_invalido_com_menos_de_5_jogadores():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))

    with pytest.raises(ValueError):
        t.validar_time()


def test_time_invalido_sem_armador():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Ala("Tatum", 0))
    t.adicionar_jogador(Pivo("Shaq", 34))

    with pytest.raises(ValueError):
        t.validar_time()


def test_time_invalido_sem_ala():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Armador("Paul", 3))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Pivo("Shaq", 34))
    t.adicionar_jogador(Armador("Kyrie", 11))

    with pytest.raises(ValueError):
        t.validar_time()


def test_time_invalido_sem_pivo():
    t = Tecnico("Kerr")

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Ala("Tatum", 0))
    t.adicionar_jogador(Armador("Paul", 3))

    with pytest.raises(ValueError):
        t.validar_time()


def test_str_tecnico():
    t = Tecnico("Kerr")

    assert str(t) == "Técnico: Kerr | 0-0 | Elenco: 0"