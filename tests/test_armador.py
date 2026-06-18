from armador import Armador


def test_criacao():
    j = Armador("Curry", 30)
    assert j.get_nome() == "Curry"
    assert j.get_numero() == 30


def test_pontos():
    j = Armador("Curry", 30)
    j.marcar_pontos(10)
    assert j.get_pontos() == 10


def test_assistencia():
    j = Armador("Curry", 30)
    j.registrar_assistencia(3)
    assert j.get_assistencias() == 3


def test_assistencia_acumulada():
    j = Armador("Curry", 30)
    j.registrar_assistencia(2)
    j.registrar_assistencia(4)
    assert j.get_assistencias() == 6