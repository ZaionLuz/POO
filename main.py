from tecnico import Tecnico
from armador import Armador
from ala import Ala
from pivo import Pivo
from partida import Partida


# 🏆 TIME DAS LENDAS
time_lendas = Tecnico("Legends Coach", "L01")

time_lendas.adicionar_jogador(Armador("Curry", 30))
time_lendas.adicionar_jogador(Ala("LeBron", 23))
time_lendas.adicionar_jogador(Ala("Durant", 7))
time_lendas.adicionar_jogador(Ala("Kawhi", 2))
time_lendas.adicionar_jogador(Pivo("Giannis", 34))


# 🚀 TIME NOVA GERAÇÃO
time_novos = Tecnico("Next Gen Coach", "N01")

time_novos.adicionar_jogador(Armador("Doncic", 77))
time_novos.adicionar_jogador(Pivo("Jokic", 15))
time_novos.adicionar_jogador(Pivo("Wembanyama", 1))
time_novos.adicionar_jogador(Ala("Tatum", 0))
time_novos.adicionar_jogador(Ala("Shai Gilgeous-Alexander", 2))


# 🏀 PARTIDA
partida = Partida(time_lendas, time_novos)
partida.simular()