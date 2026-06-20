from src.jogador import Jogador


class Pivo(Jogador):
    def __init__(self, nome, numero):
        super().__init__(nome, numero)
        self.__rebotes = 0
        self.__tocos = 0

    def registrar_rebote(self, qtd):
        if qtd > 0:
            self.__rebotes += qtd

    def registrar_toco(self, qtd):
        if qtd > 0:
            self.__tocos += qtd

    def get_rebotes(self):
        return self.__rebotes

    def get_tocos(self):
        return self.__tocos

    def estatisticas(self):
        return (
            f"Pivô: {self.get_nome()}\n"
            f"Número: {self.get_numero()}\n"
            f"Pontos: {self.get_pontos()}\n"
            f"Rebotes: {self.__rebotes}\n"
            f"Tocos: {self.__tocos}"
        )