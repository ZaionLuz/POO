from src.jogador import Jogador


class Armador(Jogador):
    def __init__(self, nome, numero):
        super().__init__(nome, numero)
        self.__assistencias = 0

    def registrar_assistencia(self, qtd):
        if qtd > 0:
            self.__assistencias += qtd

    def get_assistencias(self):
        return self.__assistencias

    def estatisticas(self):
        return (
            f"Armador: {self.get_nome()}\n"
            f"Número: {self.get_numero()}\n"
            f"Pontos: {self.get_pontos()}\n"
            f"Assistências: {self.__assistencias}"
        )