from src.tecnico import Tecnico
from src.jogador import Armador
from src.jogador import Ala
from src.jogador import Pivo
from src.partida import Partida


def criar_time_lendas():
    tecnico = Tecnico("Legends Coach")

    tecnico.adicionar_jogador(Armador("Stephen Curry", 30))
    tecnico.adicionar_jogador(Ala("LeBron James", 23))
    tecnico.adicionar_jogador(Ala("Kevin Durant", 7))
    tecnico.adicionar_jogador(Ala("Kawhi Leonard", 2))
    tecnico.adicionar_jogador(Pivo("Giannis Antetokounmpo", 34))

    return tecnico


def criar_time_nova_geracao():
    tecnico = Tecnico("Next Gen Coach")

    tecnico.adicionar_jogador(Armador("Luka Doncic", 77))
    tecnico.adicionar_jogador(Ala("Jayson Tatum", 0))
    tecnico.adicionar_jogador(Ala("Shai Gilgeous-Alexander", 2))
    tecnico.adicionar_jogador(Ala("Devin Booker", 1))
    tecnico.adicionar_jogador(Pivo("Nikola Jokic", 15))

    return tecnico


def apresentar_times(time_a, time_b):
    print("=" * 50)
    print("🏀 SIMULADOR DE PARTIDA DE BASQUETE")
    print("=" * 50)

    print(f"\n🔥 Time 1 - {time_a.get_nome()}")
    for jogador in time_a.listar_jogadores():
        print(f"   • {jogador.get_nome()} #{jogador.get_numero()}")

    print(f"\n🚀 Time 2 - {time_b.get_nome()}")
    for jogador in time_b.listar_jogadores():
        print(f"   • {jogador.get_nome()} #{jogador.get_numero()}")

    print("\n" + "=" * 50)


def main():
    time_lendas = criar_time_lendas()
    time_novos = criar_time_nova_geracao()

    apresentar_times(time_lendas, time_novos)

    partida = Partida(time_lendas, time_novos)
    partida.iniciar()


if __name__ == "__main__":
    main()