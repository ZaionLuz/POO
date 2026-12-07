"""Sistema de atributos e habilidades dos jogadores."""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import random


class Posicao(Enum):
    """Posições de basquete."""
    ARMADOR = "Armador"
    ALA = "Ala"
    PIVO = "Pivô"


class Atributo(Enum):
    """Atributos principais de um jogador."""
    # Ofensivos
    ARREMESSO_2 = "arremesso_2"      # Arremessos de 2 pontos
    ARREMESSO_3 = "arremesso_3"      # Arremessos de 3 pontos
    LAYUP = "layup"                   # Bandas/layups
    PASSE = "passe"                   # Qualidade de passe
    MANEJO = "manejo"                 # Controle de bola/drible
    REBOTE_OFENSIVO = "rebote_ofensivo"  # Rebotes ofensivos

    # Defensivos
    PERIMETRO = "perimetro"           # Defesa no perímetro
    INTERIOR = "interior"             # Defesa no garrafão
    ROUBO = "roubo"                   # Roubos de bola
    TOCO = "toco"                     # Tocos/bloqueios
    REBOTE_DEFENSIVO = "rebote_defensivo"  # Rebotes defensivos

    # Físicos/Atleticos
    VELOCIDADE = "velocidade"         # Velocidade/rapidez
    FORCA = "forca"                   # Força física
    RESISTENCIA = "resistencia"       # Resistência/fôlego
    SALTO = "salto"                   # Impulsão vertical

    # Mentais
    IQ = "iq"                         # Inteligência de jogo
    LIDERANCA = "lideranca"           # Liderança/clutch
    COMPOSTURA = "compostura"         # Controle emocional


# Pesos dos atributos por posição para cálculo do overall
PESOS_POSICAO: Dict[Posicao, Dict[Atributo, float]] = {
    Posicao.ARMADOR: {
        Atributo.ARREMESSO_3: 0.15,
        Atributo.PASSE: 0.15,
        Atributo.MANEJO: 0.15,
        Atributo.PERIMETRO: 0.10,
        Atributo.ROUBO: 0.10,
        Atributo.VELOCIDADE: 0.10,
        Atributo.IQ: 0.10,
        Atributo.COMPOSTURA: 0.05,
        Atributo.LIDERANCA: 0.05,
        Atributo.ARREMESSO_2: 0.03,
        Atributo.LAYUP: 0.02,
    },
    Posicao.ALA: {
        Atributo.ARREMESSO_2: 0.12,
        Atributo.ARREMESSO_3: 0.12,
        Atributo.LAYUP: 0.10,
        Atributo.PERIMETRO: 0.10,
        Atributo.INTERIOR: 0.10,
        Atributo.RESISTENCIA: 0.10,
        Atributo.VELOCIDADE: 0.08,
        Atributo.SALTO: 0.08,
        Atributo.IQ: 0.05,
        Atributo.PASSE: 0.05,
        Atributo.ROUBO: 0.05,
        Atributo.TOCO: 0.03,
        Atributo.FORCA: 0.02,
    },
    Posicao.PIVO: {
        Atributo.LAYUP: 0.15,
        Atributo.INTERIOR: 0.15,
        Atributo.TOCO: 0.12,
        Atributo.FORCA: 0.12,
        Atributo.SALTO: 0.10,
        Atributo.RESISTENCIA: 0.10,
        Atributo.ARREMESSO_2: 0.08,
        Atributo.REBOTE_OFENSIVO: 0.08,  # Sera adicionado via property
        Atributo.IQ: 0.05,
        Atributo.PASSE: 0.03,
        Atributo.PERIMETRO: 0.02,
    },
}


@dataclass
class Habilidades:
    """Container para todos os atributos de um jogador."""
    valores: Dict[Atributo, int] = field(default_factory=dict)

    def __post_init__(self):
        # Garantir que todos os atributos existam
        for attr in Atributo:
            if attr not in self.valores:
                self.valores[attr] = 50

    def get(self, atributo: Atributo) -> int:
        return self.valores.get(atributo, 50)

    def set(self, atributo: Atributo, valor: int) -> None:
        self.valores[atributo] = max(0, min(100, valor))

    def overall(self, posicao: Posicao) -> int:
        """Calcula overall baseado nos pesos da posição."""
        pesos = PESOS_POSICAO.get(posicao, {})
        if not pesos:
            return sum(self.valores.values()) // len(self.valores)

        total = 0
        peso_total = 0
        for attr, peso in pesos.items():
            total += self.get(attr) * peso
            peso_total += peso

        return round(total / peso_total) if peso_total > 0 else 50

    def __getitem__(self, attr: Atributo) -> int:
        return self.get(attr)

    def __setitem__(self, attr: Atributo, valor: int) -> None:
        self.set(attr, valor)


def gerar_habilidades_aleatorias(posicao: Posicao, base: int = 60, variacao: int = 15) -> Habilidades:
    """Gera habilidades aleatórias adequadas para a posição."""
    h = Habilidades()

    # Atributos-chave por posição recebem boost
    chaves = {
        Posicao.ARMADOR: [Atributo.PASSE, Atributo.MANEJO, Atributo.ARREMESSO_3, Atributo.VELOCIDADE, Atributo.IQ],
        Posicao.ALA: [Atributo.ARREMESSO_2, Atributo.ARREMESSO_3, Atributo.LAYUP, Atributo.PERIMETRO, Atributo.SALTO],
        Posicao.PIVO: [Atributo.LAYUP, Atributo.INTERIOR, Atributo.TOCO, Atributo.FORCA, Atributo.SALTO],
    }

    for attr in Atributo:
        valor = base + random.randint(-variacao, variacao)
        if attr in chaves.get(posicao, []):
            valor += 10  # Boost nos atributos-chave
        h.set(attr, valor)

    return h


def criar_habilidades_lenda(nome: str, posicao: Posicao) -> Habilidades:
    """Cria habilidades baseadas em lendas reais."""
    lendas = {
        "Stephen Curry": {
            Posicao.ARMADOR: {Atributo.ARREMESSO_3: 99, Atributo.MANEJO: 95, Atributo.PASSE: 88,
                             Atributo.VELOCIDADE: 85, Atributo.IQ: 92, Atributo.COMPOSTURA: 95}
        },
        "LeBron James": {
            Posicao.ALA: {Atributo.ARREMESSO_2: 92, Atributo.LAYUP: 98, Atributo.PASSE: 95,
                         Atributo.FORCA: 97, Atributo.VELOCIDADE: 88, Atributo.IQ: 98, Atributo.LIDERANCA: 99}
        },
        "Kevin Durant": {
            Posicao.ALA: {Atributo.ARREMESSO_2: 95, Atributo.ARREMESSO_3: 90, Atributo.LAYUP: 94,
                         Atributo.SALTO: 92, Atributo.MANEJO: 88, Atributo.COMPOSTURA: 93}
        },
        "Giannis Antetokounmpo": {
            Posicao.PIVO: {Atributo.LAYUP: 97, Atributo.FORCA: 96, Atributo.VELOCIDADE: 90,
                          Atributo.SALTO: 95, Atributo.INTERIOR: 93, Atributo.TOCO: 88, Atributo.RESISTENCIA: 92}
        },
        "Nikola Jokic": {
            Posicao.PIVO: {Atributo.PASSE: 98, Atributo.ARREMESSO_2: 92, Atributo.LAYUP: 90,
                          Atributo.IQ: 99, Atributo.MANEJO: 85, Atributo.COMPOSTURA: 95}
        },
        "Luka Doncic": {
            Posicao.ARMADOR: {Atributo.PASSE: 96, Atributo.ARREMESSO_2: 90, Atributo.ARREMESSO_3: 85,
                             Atributo.MANEJO: 92, Atributo.IQ: 97, Atributo.LIDERANCA: 94, Atributo.COMPOSTURA: 93}
        },
        "Jayson Tatum": {
            Posicao.ALA: {Atributo.ARREMESSO_2: 90, Atributo.ARREMESSO_3: 88, Atributo.LAYUP: 92,
                         Atributo.PERIMETRO: 88, Atributo.SALTO: 88, Atributo.IQ: 90, Atributo.COMPOSTURA: 88}
        },
        "Shai Gilgeous-Alexander": {
            Posicao.ALA: {Atributo.ARREMESSO_2: 92, Atributo.LAYUP: 94, Atributo.MANEJO: 93,
                         Atributo.PERIMETRO: 90, Atributo.ROUBO: 88, Atributo.IQ: 92, Atributo.COMPOSTURA: 90}
        },
        "Devin Booker": {
            Posicao.ALA: {Atributo.ARREMESSO_2: 93, Atributo.ARREMESSO_3: 88, Atributo.LAYUP: 90,
                         Atributo.MANEJO: 90, Atributo.COMPOSTURA: 92, Atributo.IQ: 88}
        },
    }

    h = gerar_habilidades_aleatorias(posicao, base=75, variacao=10)

    if nome in lendas and posicao in lendas[nome]:
        for attr, valor in lendas[nome][posicao].items():
            h.set(attr, valor)

    return h