import random


class Partida:
    def __init__(self, time_a, time_b):
        self.time_a = time_a
        self.time_b = time_b

        self.placar_a = 0
        self.placar_b = 0

    def iniciar(self):
        # Valida os times antes de começar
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

            print(
                f"Q{q}: "
                f"{self.time_a.get_nome()} {pontos_a} x {pontos_b} {self.time_b.get_nome()}"
            )

        self._resultado_final()

    def _jogar_quarto(self):
        pontos_a = 0
        pontos_b = 0

        # Mais posses para gerar placares realistas
        for _ in range(20):
            pontos_a += self._acao(self.time_a)
            pontos_b += self._acao(self.time_b)

        return pontos_a, pontos_b

    def _acao(self, tecnico):
        jogadores = tecnico.listar_jogadores()

        if not jogadores:
            return 0

        jogador = random.choice(jogadores)

        acao = random.choices(
            ["ponto2", "ponto3", "assist", "rebote"],
            weights=[50, 25, 15, 10]
        )[0]

        if acao == "ponto2":
            pontos = 2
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
        print(f"{self.time_a.get_nome()}: {self.placar_a}")
        print(f"{self.time_b.get_nome()}: {self.placar_b}")

        if self.placar_a > self.placar_b:
            print(f"\n🏆 {self.time_a.get_nome()} venceu!")
        elif self.placar_b > self.placar_a:
            print(f"\n🏆 {self.time_b.get_nome()} venceu!")
        else:
            print("\n⚖️ Empate!")

        # MVP
        todos = (
            self.time_a.listar_jogadores()
            + self.time_b.listar_jogadores()
        )

        mvp = max(todos, key=lambda jogador: jogador.get_pontos())

        print(
            f"\n🏅 MVP DA PARTIDA: "
            f"{mvp.get_nome()} ({mvp.get_pontos()} pontos)"
        )

        print("\n📈 ESTATÍSTICAS DOS JOGADORES\n")

        for jogador in self.time_a.listar_jogadores():
            print(jogador.estatisticas())
            print("-" * 30)

        for jogador in self.time_b.listar_jogadores():
            print(jogador.estatisticas())
            print("-" * 30)

        print("\n⭐ FIM DE JOGO")