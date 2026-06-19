import random


class Partida:
    def __init__(self, time_a, time_b):
        self.time_a = time_a
        self.time_b = time_b

        self.placar_a = 0
        self.placar_b = 0

    def iniciar(self):
        # valida os dois times antes de começar
        self.time_a.validar_time()
        self.time_b.validar_time()

        print("\n🏀 Partida iniciada!")
        self.simular()

    def simular(self):
        print("\n🏀 INICIANDO PARTIDA (4 QUARTOS)\n")

        for q in range(1, 5):
            print(f"\n🔥 QUARTO {q}")

            pontos_a, pontos_b = self._jogar_quarto()

            self.placar_a += pontos_a
            self.placar_b += pontos_b

            print(f"Q{q}: Time A {pontos_a} x {pontos_b} Time B")

        self._resultado_final()

    def _jogar_quarto(self):
        pontos_a = 0
        pontos_b = 0

        for _ in range(20):  # posses por quarto
            pontos_a += self._acao(self.time_a)
            pontos_b += self._acao(self.time_b)

        return pontos_a, pontos_b

    def _acao(self, tecnico):
        if not tecnico.listar_jogadores():
            return 0

        jogador = random.choice(tecnico.listar_jogadores())

        acao = random.choices(
            ["ponto2", "ponto3", "assist", "rebote"],
            weights=[45, 25, 15, 15]
        )[0]

        if acao == "ponto2":
            pontos = random.randint(2, 3)
            jogador.marcar_pontos(pontos)
            return pontos

        elif acao == "ponto3":
            pontos = 3
            jogador.marcar_pontos(pontos)
            return pontos

        elif acao == "assist" and hasattr(jogador, "registrar_assistencia"):
            jogador.registrar_assistencia(1)

        elif acao == "rebote" and hasattr(jogador, "registrar_rebote"):
            jogador.registrar_rebote(1)

        return 0

    def _resultado_final(self):
        print("\n📊 PLACAR FINAL")
        print(f"Time A: {self.placar_a}")
        print(f"Time B: {self.placar_b}")

        if self.placar_a > self.placar_b:
            print("🏆 Time A venceu!")
        elif self.placar_b > self.placar_a:
            print("🏆 Time B venceu!")
        else:
            print("⚖️ Empate!")

        print("\n⭐ FIM DE JOGO")