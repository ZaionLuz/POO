from ala import Ala


def test_criacao():
    j = Ala("LeBron", 23)
    assert j.get_nome() == "LeBron"
    assert j.get_numero() == 23


def test_rebotes():
    j = Ala("LeBron", 23)
    j.registrar_rebote(5)
    assert j.get_rebotes() == 5


def test_pontos():
    j = Ala("LeBron", 23)
    j.marcar_pontos(8)
    assert j.get_pontos() == 8


def test_rebotes_acumulados():
    j = Ala("LeBron", 23)
    j.registrar_rebote(2)
    j.registrar_rebote(3)
    assert j.get_rebotes() == 5