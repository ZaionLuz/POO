from src.pivo import Pivo


def test_criacao():
    j = Pivo("Jokic", 15)

    assert j.get_nome() == "Jokic"
    assert j.get_numero() == 15
    assert j.get_pontos() == 0
    assert j.get_rebotes() == 0
    assert j.get_tocos() == 0


def test_rebotes():
    j = Pivo("Jokic", 15)

    j.registrar_rebote(6)

    assert j.get_rebotes() == 6


def test_rebotes_invalidos_nao_somam():
    j = Pivo("Jokic", 15)

    j.registrar_rebote(-2)
    j.registrar_rebote(0)

    assert j.get_rebotes() == 0


def test_tocos():
    j = Pivo("Jokic", 15)

    j.registrar_toco(3)

    assert j.get_tocos() == 3


def test_tocos_invalidos_nao_somam():
    j = Pivo("Jokic", 15)

    j.registrar_toco(-1)
    j.registrar_toco(0)

    assert j.get_tocos() == 0


def test_pontos():
    j = Pivo("Jokic", 15)

    j.marcar_pontos(12)

    assert j.get_pontos() == 12


def test_estatisticas():
    j = Pivo("Jokic", 15)

    j.marcar_pontos(20)
    j.registrar_rebote(8)
    j.registrar_toco(2)

    texto = j.estatisticas()

    assert "Pivô: Jokic" in texto
    assert "Número: 15" in texto
    assert "Pontos: 20" in texto
    assert "Rebotes: 8" in texto
    assert "Tocos: 2" in texto