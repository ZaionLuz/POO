class Tecnico:
    def __init__(self, nome, registro):
        self.__nome = nome
        self.__registro = registro
        self.__jogadores = []

    def adicionar_jogador(self, jogador):
        self.__jogadores.append(jogador)

    def listar_jogadores(self):
        return self.__jogadores

    def __str__(self):
        return f"Técnico: {self.__nome} | Registro: {self.__registro}"