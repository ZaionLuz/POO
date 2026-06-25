from src.armador import Armador


def test_criacao():
    j = Armador("Curry", 30)

    assert j.get_nome() == "Curry"
    assert j.get_numero() == 30
    assert j.get_pontos() == 0
    assert j.get_assistencias() == 0


def test_pontos():
    j = Armador("Curry", 30)

    j.marcar_pontos(10)

    assert j.get_pontos() == 10


def test_pontos_invalidos_nao_somam():
    j = Armador("Curry", 30)

    j.marcar_pontos(-3)
    j.marcar_pontos(0)

    assert j.get_pontos() == 0


def test_assistencia():
    j = Armador("Curry", 30)

    j.registrar_assistencia(3)

    assert j.get_assistencias() == 3


def test_assistencia_acumulada():
    j = Armador("Curry", 30)

    j.registrar_assistencia(2)
    j.registrar_assistencia(4)

    assert j.get_assistencias() == 6


def test_assistencia_invalida_nao_soma():
    j = Armador("Curry", 30)

    j.registrar_assistencia(-1)
    j.registrar_assistencia(0)

    assert j.get_assistencias() == 0


def test_estatisticas():
    j = Armador("Curry", 30)

    j.marcar_pontos(15)
    j.registrar_assistencia(7)

    texto = j.estatisticas()

    assert "Armador: Curry" in texto
    assert "Número: 30" in texto
    assert "Pontos: 15" in texto
    assert "Assistências: 7" in texto