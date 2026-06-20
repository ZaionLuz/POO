from src.jogador import Jogador


class Ala(Jogador):
    def __init__(self, nome, numero):
        super().__init__(nome, numero)
        self.__rebotes = 0

    def registrar_rebote(self, qtd):
        if qtd > 0:
            self.__rebotes += qtd

    def get_rebotes(self):
        return self.__rebotes

    def estatisticas(self):
        return (
            f"Ala: {self.get_nome()}\n"
            f"Número: {self.get_numero()}\n"
            f"Pontos: {self.get_pontos()}\n"
            f"Rebotes: {self.__rebotes}"
        )