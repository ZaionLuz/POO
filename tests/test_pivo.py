from pivo import Pivo


def test_criacao():
    j = Pivo("Jokic", 15)
    assert j.get_nome() == "Jokic"
    assert j.get_numero() == 15


def test_rebotes():
    j = Pivo("Jokic", 15)
    j.registrar_rebote(6)
    assert j.get_rebotes() == 6


def test_tocos():
    j = Pivo("Jokic", 15)
    j.registrar_toco(3)
    assert j.get_tocos() == 3


def test_pontos():
    j = Pivo("Jokic", 15)
    j.marcar_pontos(12)
    assert j.get_pontos() == 12