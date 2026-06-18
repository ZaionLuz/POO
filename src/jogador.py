from abc import ABC, abstractmethod


class Jogador(ABC):
    def __init__(self, nome, numero):
        self.__nome = nome
        self.__numero = numero
        self.__pontos = 0

    def marcar_pontos(self, qtd):
        if qtd > 0:
            self.__pontos += qtd

    def get_nome(self):
        return self.__nome

    def get_numero(self):
        return self.__numero

    def get_pontos(self):
        return self.__pontos

    @abstractmethod
    def estatisticas(self):
        pass