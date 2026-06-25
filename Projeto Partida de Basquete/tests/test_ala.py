from src.ala import Ala


def test_criacao():
    j = Ala("LeBron", 23)

    assert j.get_nome() == "LeBron"
    assert j.get_numero() == 23
    assert j.get_pontos() == 0
    assert j.get_rebotes() == 0


def test_pontos():
    j = Ala("LeBron", 23)

    j.marcar_pontos(8)

    assert j.get_pontos() == 8


def test_pontos_invalidos_nao_somam():
    j = Ala("LeBron", 23)

    j.marcar_pontos(-5)
    j.marcar_pontos(0)

    assert j.get_pontos() == 0


def test_rebotes():
    j = Ala("LeBron", 23)

    j.registrar_rebote(5)

    assert j.get_rebotes() == 5


def test_rebotes_acumulados():
    j = Ala("LeBron", 23)

    j.registrar_rebote(2)
    j.registrar_rebote(3)

    assert j.get_rebotes() == 5


def test_rebote_invalido_nao_soma():
    j = Ala("LeBron", 23)

    j.registrar_rebote(-2)
    j.registrar_rebote(0)

    assert j.get_rebotes() == 0


def test_estatisticas():
    j = Ala("LeBron", 23)

    j.marcar_pontos(10)
    j.registrar_rebote(4)

    texto = j.estatisticas()

    assert "Ala: LeBron" in texto
    assert "Número: 23" in texto
    assert "Pontos: 10" in texto
    assert "Rebotes: 4" in texto