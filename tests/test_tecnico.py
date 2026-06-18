from tecnico import Tecnico
from armador import Armador
from ala import Ala


def test_criacao():
    t = Tecnico("Kerr", "A01")
    assert "Kerr" in str(t)


def test_lista_vazia():
    t = Tecnico("Kerr", "A01")
    assert len(t.listar_jogadores()) == 0


def test_adicionar():
    t = Tecnico("Kerr", "A01")
    t.adicionar_jogador(Armador("Curry", 30))

    assert len(t.listar_jogadores()) == 1


def test_multiplos():
    t = Tecnico("Kerr", "A01")
    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))

    assert len(t.listar_jogadores()) == 2