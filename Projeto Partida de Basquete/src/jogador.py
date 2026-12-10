"""Classe base para jogadores de basquete."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, List
from enum import Enum
import random

from .atributos import Posicao, Atributo, Habilidades, gerar_habilidades_aleatorias, criar_habilidades_lenda


class StatusJogador(Enum):
    """Status do jogador durante a partida."""
    BANCO = "banco"
    QUADRA = "quadra"
    LESIONADO = "lesionado"
    FALTAS = "faltas"  # 5 faltas = fora
    EXPULSO = "expulso"


@dataclass
class EstatisticasJogo:
    """Estatísticas acumuladas em uma partida."""
    pontos: int = 0
    arremessos_2_tentados: int = 0
    arremessos_2_convertidos: int = 0
    arremessos_3_tentados: int = 0
    arremessos_3_convertidos: int = 0
    lances_livres_tentados: int = 0
    lances_livres_convertidos: int = 0
    assistencias: int = 0
    rebotes_ofensivos: int = 0
    rebotes_defensivos: int = 0
    roubos: int = 0
    tocos: int = 0
    turnovers: int = 0
    faltas_pessoais: int = 0
    faltas_tecnicas: int = 0
    minutos_jogados: float = 0.0
    plus_minus: int = 0

    @property
    def rebotes(self) -> int:
        return self.rebotes_ofensivos + self.rebotes_defensivos

    @property
    def arremessos_tentados(self) -> int:
        return self.arremessos_2_tentados + self.arremessos_3_tentados

    @property
    def arremessos_convertidos(self) -> int:
        return self.arremessos_2_convertidos + self.arremessos_3_convertidos

    @property
    def fg_pct(self) -> float:
        if self.arremessos_tentados == 0:
            return 0.0
        return round(self.arremessos_convertidos / self.arremessos_tentados * 100, 1)

    @property
    def fg3_pct(self) -> float:
        if self.arremessos_3_tentados == 0:
            return 0.0
        return round(self.arremessos_3_convertidos / self.arremessos_3_tentados * 100, 1)

    @property
    def ft_pct(self) -> float:
        if self.lances_livres_tentados == 0:
            return 0.0
        return round(self.lances_livres_convertidos / self.lances_livres_tentados * 100, 1)


class Jogador(ABC):
    """Classe base abstrata para todos os jogadores."""

    LIMITE_FALTAS = 6  # regra da NBA (exclusão na 6ª falta)

    def __init__(
        self,
        nome: str,
        numero: int,
        posicao: Posicao,
        habilidades: Optional[Habilidades] = None,
        idade: int = 25,
        altura: int = 195,  # cm
        peso: int = 95,     # kg
    ):
        self._nome = nome
        self._numero = numero
        self._posicao = posicao
        self._idade = idade
        self._altura = altura
        self._peso = peso

        # Habilidades
        self._habilidades = habilidades or gerar_habilidades_aleatorias(posicao)

        # Estado da partida
        self._status = StatusJogador.BANCO
        self._fadiga = 0  # 0-100
        self._lesionado = False
        self._tempo_lesao = 0  # quartos restantes
        self._energia_max = self._habilidades.get(Atributo.RESISTENCIA)

        # Estatísticas
        self._stats_jogo = EstatisticasJogo()
        self._stats_carreira: Dict[str, EstatisticasJogo] = {}  # season -> stats

        # Histórico
        self._partidas_jogadas = 0
        self._titulos = 0
        self._mvp_finais = 0
        self._all_star = 0

    # ==================== PROPRIEDADES BÁSICAS ====================

    @property
    def nome(self) -> str:
        return self._nome

    @property
    def numero(self) -> int:
        return self._numero

    @property
    def posicao(self) -> Posicao:
        return self._posicao

    @property
    def idade(self) -> int:
        return self._idade

    @property
    def altura(self) -> int:
        return self._altura

    @property
    def peso(self) -> int:
        return self._peso

    @property
    def habilidades(self) -> Habilidades:
        return self._habilidades

    @property
    def overall(self) -> int:
        return self._habilidades.overall(self._posicao)

    # ==================== ESTADO DA PARTIDA ====================

    @property
    def status(self) -> StatusJogador:
        return self._status

    @status.setter
    def status(self, valor: StatusJogador) -> None:
        self._status = valor

    @property
    def fadiga(self) -> int:
        return self._fadiga

    @property
    def lesionado(self) -> bool:
        return self._lesionado

    @property
    def pode_jogar(self) -> bool:
        return (
            self._status == StatusJogador.QUADRA
            and not self._lesionado
            and self._fadiga < 95
            and self._stats_jogo.faltas_pessoais < self.LIMITE_FALTAS
        )

    @property
    def disponivel(self) -> bool:
        """Pode entrar em quadra (reserva descansado, sem lesão, sem estourar faltas)."""
        return (
            not self._lesionado
            and self._fadiga < 70
            and self._stats_jogo.faltas_pessoais < self.LIMITE_FALTAS
            and self._status != StatusJogador.EXPULSO
        )

    def entrar_quadra(self) -> bool:
        if self._lesionado or self._fadiga >= 95:
            return False
        self._status = StatusJogador.QUADRA
        return True

    def sair_quadra(self) -> None:
        self._status = StatusJogador.BANCO

    def adicionar_fadiga(self, quantidade: int) -> None:
        self._fadiga = min(100, self._fadiga + quantidade)
        if self._fadiga >= 95 and self._status == StatusJogador.QUADRA:
            self._status = StatusJogador.FALTAS  # Usando FALTAS como "exausto"

    def recuperar_fadiga(self, quantidade: int) -> None:
        self._fadiga = max(0, self._fadiga - quantidade)

    def lesionar(self, gravidade: int = 1) -> None:
        self._lesionado = True
        self._tempo_lesao = gravidade
        self._status = StatusJogador.LESIONADO

    def curar(self) -> None:
        self._lesionado = False
        self._tempo_lesao = 0
        if self._status == StatusJogador.LESIONADO:
            self._status = StatusJogador.BANCO

    def processar_fim_quarto(self) -> None:
        if self._tempo_lesao > 0:
            self._tempo_lesao -= 1
            if self._tempo_lesao == 0:
                self.curar()

        # Recupera fadiga no banco
        if self._status == StatusJogador.BANCO:
            self.recuperar_fadiga(15)
        elif self._status == StatusJogador.QUADRA:
            self.recuperar_fadiga(5)

    def adicionar_falta(self) -> bool:
        self._stats_jogo.faltas_pessoais += 1
        if self._stats_jogo.faltas_pessoais >= self.LIMITE_FALTAS:
            self._status = StatusJogador.FALTAS
            return True  # Disqualified
        return False

    def adicionar_falta_tecnica(self) -> None:
        self._stats_jogo.faltas_tecnicas += 1
        if self._stats_jogo.faltas_tecnicas >= 2:
            self._status = StatusJogador.EXPULSO

    # ==================== ESTATÍSTICAS ====================

    @property
    def stats(self) -> EstatisticasJogo:
        return self._stats_jogo

    def zerar_stats_jogo(self) -> None:
        self._stats_jogo = EstatisticasJogo()

    def marcar_pontos(self, qtd: int, tipo: str = "2") -> None:
        if qtd > 0:
            self._stats_jogo.pontos += qtd
            if tipo == "2":
                self._stats_jogo.arremessos_2_convertidos += 1
                self._stats_jogo.arremessos_2_tentados += 1
            elif tipo == "3":
                self._stats_jogo.arremessos_3_convertidos += 1
                self._stats_jogo.arremessos_3_tentados += 1
            elif tipo == "FT":
                self._stats_jogo.lances_livres_convertidos += 1
                self._stats_jogo.lances_livres_tentados += 1

    def registrar_arremesso_2(self, convertido: bool) -> None:
        self._stats_jogo.arremessos_2_tentados += 1
        if convertido:
            self._stats_jogo.arremessos_2_convertidos += 1
            self._stats_jogo.pontos += 2

    def registrar_arremesso_3(self, convertido: bool) -> None:
        self._stats_jogo.arremessos_3_tentados += 1
        if convertido:
            self._stats_jogo.arremessos_3_convertidos += 1
            self._stats_jogo.pontos += 3

    def registrar_lance_livre(self, convertido: bool) -> None:
        self._stats_jogo.lances_livres_tentados += 1
        if convertido:
            self._stats_jogo.lances_livres_convertidos += 1
            self._stats_jogo.pontos += 1

    def registrar_assistencia(self, qtd: int = 1) -> None:
        if qtd > 0:
            self._stats_jogo.assistencias += qtd

    def registrar_rebote(self, qtd: int = 1) -> None:
        """Registra rebotes genéricos (contados como defensivos)."""
        if qtd > 0:
            self._stats_jogo.rebotes_defensivos += qtd

    def registrar_rebote_ofensivo(self) -> None:
        self._stats_jogo.rebotes_ofensivos += 1

    def registrar_rebote_defensivo(self) -> None:
        self._stats_jogo.rebotes_defensivos += 1

    def registrar_roubo(self) -> None:
        self._stats_jogo.roubos += 1

    def registrar_toco(self, qtd: int = 1) -> None:
        if qtd > 0:
            self._stats_jogo.tocos += qtd

    def registrar_turnover(self) -> None:
        self._stats_jogo.turnovers += 1

    def adicionar_minutos(self, minutos: float) -> None:
        self._stats_jogo.minutos_jogados += minutos

    def ajustar_plus_minus(self, valor: int) -> None:
        self._stats_jogo.plus_minus += valor

    # ==================== HABILIDADES (DELEGAÇÃO) ====================

    def get_habilidade(self, atributo: Atributo) -> int:
        return self._habilidades.get(atributo)

    def get_habilidade_efetiva(self, atributo: Atributo) -> int:
        """Retorna habilidade ajustada por fadiga."""
        base = self.get_habilidade(atributo)
        if self._fadiga > 50:
            penalty = int((self._fadiga - 50) * 0.5)
            return max(0, base - penalty)
        return base

    # ==================== COMPATIBILIDADE (API simples) ====================

    def get_nome(self) -> str:
        return self._nome

    def get_numero(self) -> int:
        return self._numero

    def get_pontos(self) -> int:
        return self._stats_jogo.pontos

    def get_rebotes(self) -> int:
        return self._stats_jogo.rebotes

    def get_assistencias(self) -> int:
        return self._stats_jogo.assistencias

    def get_tocos(self) -> int:
        return self._stats_jogo.tocos

    # ==================== CARREIRA ====================

    def finalizar_partida(self, time_venceu: bool, diferenca: int) -> None:
        self._partidas_jogadas += 1
        if time_venceu:
            self.ajustar_plus_minus(diferenca)
        else:
            self.ajustar_plus_minus(-diferenca)

    def adicionar_titulo(self) -> None:
        self._titulos += 1

    def adicionar_mvp_finais(self) -> None:
        self._mvp_finais += 1

    def adicionar_all_star(self) -> None:
        self._all_star += 1

    # ==================== MÉTODOS ABSTRATOS ====================

    @abstractmethod
    def estatisticas(self) -> str:
        pass

    @abstractmethod
    def tipo_jogador(self) -> str:
        pass

    # ==================== REPR ====================

    def __str__(self) -> str:
        return f"{self.tipo_jogador()}: {self._nome} #{self._numero} (OVR: {self.overall})"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(nome={self._nome!r}, numero={self._numero}, posicao={self._posicao.value}, overall={self.overall})"


class Armador(Jogador):
    """Armador (Point Guard) - General da quadra."""

    def __init__(
        self,
        nome: str,
        numero: int,
        habilidades: Optional[Habilidades] = None,
        idade: int = 25,
        altura: int = 188,
        peso: int = 86,
    ):
        super().__init__(nome, numero, Posicao.ARMADOR, habilidades, idade, altura, peso)

    def tipo_jogador(self) -> str:
        return "Armador"

    def estatisticas(self) -> str:
        s = self._stats_jogo
        return (
            f"{self.tipo_jogador()}: {self._nome} #{self._numero}\n"
            f"  PTS: {s.pontos} | AST: {s.assistencias} | REB: {s.rebotes} | STL: {s.roubos} | TO: {s.turnovers}\n"
            f"  FG: {s.arremessos_convertidos}/{s.arremessos_tentados} ({s.fg_pct}%) | "
            f"3PT: {s.arremessos_3_convertidos}/{s.arremessos_3_tentados} ({s.fg3_pct}%) | "
            f"FT: {s.lances_livres_convertidos}/{s.lances_livres_tentados} ({s.ft_pct}%)\n"
            f"  MIN: {s.minutos_jogados:.1f} | +/-: {s.plus_minus:+d} | FALTAS: {s.faltas_pessoais}"
        )

    def rating_playmaking(self) -> int:
        """Rating específico para criação de jogadas."""
        return (
            self.get_habilidade_efetiva(Atributo.PASSE) * 3 +
            self.get_habilidade_efetiva(Atributo.MANEJO) * 2 +
            self.get_habilidade_efetiva(Atributo.IQ) * 2 +
            self.get_habilidade_efetiva(Atributo.VELOCIDADE)
        ) // 8


class Ala(Jogador):
    """Ala (Small Forward) - Versátil, dois lados da quadra."""

    def __init__(
        self,
        nome: str,
        numero: int,
        habilidades: Optional[Habilidades] = None,
        idade: int = 25,
        altura: int = 201,
        peso: int = 98,
    ):
        super().__init__(nome, numero, Posicao.ALA, habilidades, idade, altura, peso)

    def tipo_jogador(self) -> str:
        return "Ala"

    def estatisticas(self) -> str:
        s = self._stats_jogo
        return (
            f"{self.tipo_jogador()}: {self._nome} #{self._numero}\n"
            f"  PTS: {s.pontos} | REB: {s.rebotes} ({s.rebotes_ofensivos}O/{s.rebotes_defensivos}D) | "
            f"AST: {s.assistencias} | STL: {s.roubos} | BLK: {s.tocos}\n"
            f"  FG: {s.arremessos_convertidos}/{s.arremessos_tentados} ({s.fg_pct}%) | "
            f"3PT: {s.arremessos_3_convertidos}/{s.arremessos_3_tentados} ({s.fg3_pct}%) | "
            f"FT: {s.lances_livres_convertidos}/{s.lances_livres_tentados} ({s.ft_pct}%)\n"
            f"  MIN: {s.minutos_jogados:.1f} | +/-: {s.plus_minus:+d} | FALTAS: {s.faltas_pessoais}"
        )

    def rating_two_way(self) -> int:
        """Rating duas vias (ataque + defesa)."""
        return (
            self.get_habilidade_efetiva(Atributo.ARREMESSO_2) * 2 +
            self.get_habilidade_efetiva(Atributo.ARREMESSO_3) * 2 +
            self.get_habilidade_efetiva(Atributo.PERIMETRO) * 2 +
            self.get_habilidade_efetiva(Atributo.INTERIOR) +
            self.get_habilidade_efetiva(Atributo.SALTO) +
            self.get_habilidade_efetiva(Atributo.RESISTENCIA)
        ) // 9


class Pivo(Jogador):
    """Pivô (Center) - Protetor do garrafão."""

    def __init__(
        self,
        nome: str,
        numero: int,
        habilidades: Optional[Habilidades] = None,
        idade: int = 26,
        altura: int = 211,
        peso: int = 113,
    ):
        super().__init__(nome, numero, Posicao.PIVO, habilidades, idade, altura, peso)

    def tipo_jogador(self) -> str:
        return "Pivô"

    def estatisticas(self) -> str:
        s = self._stats_jogo
        return (
            f"{self.tipo_jogador()}: {self._nome} #{self._numero}\n"
            f"  PTS: {s.pontos} | REB: {s.rebotes} ({s.rebotes_ofensivos}O/{s.rebotes_defensivos}D) | "
            f"BLK: {s.tocos} | AST: {s.assistencias} | STL: {s.roubos}\n"
            f"  FG: {s.arremessos_convertidos}/{s.arremessos_tentados} ({s.fg_pct}%) | "
            f"FT: {s.lances_livres_convertidos}/{s.lances_livres_tentados} ({s.ft_pct}%)\n"
            f"  MIN: {s.minutos_jogados:.1f} | +/-: {s.plus_minus:+d} | FALTAS: {s.faltas_pessoais}"
        )

    def rating_interior(self) -> int:
        """Rating jogo interior."""
        return (
            self.get_habilidade_efetiva(Atributo.LAYUP) * 3 +
            self.get_habilidade_efetiva(Atributo.INTERIOR) * 2 +
            self.get_habilidade_efetiva(Atributo.TOCO) * 2 +
            self.get_habilidade_efetiva(Atributo.FORCA) * 2 +
            self.get_habilidade_efetiva(Atributo.SALTO)
        ) // 10