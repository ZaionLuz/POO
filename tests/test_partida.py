from tecnico import Tecnico
from armador import Armador
from ala import Ala
from pivo import Pivo
from partida import Partida


def test_criacao_partida():
    a = Tecnico("A", "1")
    b = Tecnico("B", "2")
    p = Partida(a, b)

    assert p is not None


def test_time_a_jogadores():
    t = Tecnico("A", "1")
    t.adicionar_jogador(Armador("Curry", 30))

    assert len(t.listar_jogadores()) == 1


def test_time_b_jogadores():
    t = Tecnico("B", "2")
    t.adicionar_jogador(Ala("LeBron", 23))

    assert len(t.listar_jogadores()) == 1


def test_simulacao_nao_quebra():
    a = Tecnico("A", "1")
    b = Tecnico("B", "2")

    a.adicionar_jogador(Armador("Curry", 30))
    b.adicionar_jogador(Armador("Trae", 11))

    p = Partida(a, b)
    p.simular()

    assert True


def test_pontos_variando():
    a = Tecnico("A", "1")
    b = Tecnico("B", "2")

    a.adicionar_jogador(Armador("Curry", 30))
    b.adicionar_jogador(Armador("Doncic", 77))

    p = Partida(a, b)
    p.simular()

    total_a = p.placar_a
    total_b = p.placar_b

    assert total_a > 0
    assert total_b > 0