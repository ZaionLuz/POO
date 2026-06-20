from src.jogador import Jogador

class Tecnico:
    def __init__(self, nome):
        self.__nome = nome
        self.__jogadores = []

    def adicionar_jogador(self, jogador):
        if len(self.__jogadores) >= 5:
            raise ValueError("Um time não pode ter mais de 5 jogadores.")

        self.__jogadores.append(jogador)

    def listar_jogadores(self):
        return self.__jogadores

    def validar_time(self):
        if len(self.__jogadores) != 5:
            raise ValueError("O time precisa ter exatamente 5 jogadores para iniciar a partida.")

        tem_armador = any(j.__class__.__name__ == "Armador" for j in self.__jogadores)
        tem_ala = any(j.__class__.__name__ == "Ala" for j in self.__jogadores)
        tem_pivo = any(j.__class__.__name__ == "Pivo" for j in self.__jogadores)

        if not (tem_armador and tem_ala and tem_pivo):
            raise ValueError("O time precisa ter pelo menos 1 Armador, 1 Ala e 1 Pivô.")

        return True

    def get_nome(self):
        return self.__nome

    def __str__(self):
        return f"Técnico: {self.__nome} | Jogadores: {len(self.__jogadores)}"