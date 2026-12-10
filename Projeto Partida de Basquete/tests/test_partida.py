import pytest

from src.tecnico import Tecnico
from src.jogador import Armador
from src.jogador import Ala
from src.jogador import Pivo
from src.partida import Partida


def montar_time(nome="Time"):
    t = Tecnico(nome)

    t.adicionar_jogador(Armador("Curry", 30))
    t.adicionar_jogador(Ala("LeBron", 23))
    t.adicionar_jogador(Ala("KD", 7))
    t.adicionar_jogador(Pivo("Jokic", 15))
    t.adicionar_jogador(Ala("Tatum", 0))

    return t


def test_partida_criacao():
    time_a = montar_time("A")
    time_b = montar_time("B")

    p = Partida(time_a, time_b)

    assert p.time_a == time_a
    assert p.time_b == time_b
    assert p.placar_a == 0
    assert p.placar_b == 0


def test_simulacao_nao_quebra():
    p = Partida(montar_time("A"), montar_time("B"))

    p.simular()

    assert p.placar_a >= 0
    assert p.placar_b >= 0


def test_iniciar_funciona():
    p = Partida(montar_time("A"), montar_time("B"))

    p.iniciar()

    assert p.placar_a >= 0
    assert p.placar_b >= 0


def test_time_invalido_bloqueia():
    t1 = Tecnico("A")
    t2 = montar_time("B")

    p = Partida(t1, t2)

    with pytest.raises(ValueError):
        p.iniciar()


def test_jogar_quarto_retorna_pontos():
    p = Partida(montar_time("A"), montar_time("B"))

    pontos_a, pontos_b = p._jogar_quarto()

    assert pontos_a >= 0
    assert pontos_b >= 0


def test_acao_sem_jogadores_retorna_zero():
    tecnico = Tecnico("Vazio")
    p = Partida(tecnico, montar_time("B"))

    assert p._acao(tecnico) == 0