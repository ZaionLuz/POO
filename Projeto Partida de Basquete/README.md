🏀 Sistema de Gestão e Simulação de Partidas de Basquete (POO)
📌 Descrição

Este projeto simula partidas de basquete utilizando Programação Orientada a Objetos (POO) em Python.

O sistema permite a criação de jogadores, montagem de times com técnicos e execução de partidas completas com simulação dinâmica em 4 quartos.

Durante a simulação, ações dos jogadores geram pontuação e estatísticas individuais, resultando em um placar final e na definição do vencedor.

🧠 Conceitos de Programação Orientada a Objetos

Este projeto aplica os principais pilares da POO:

Abstração: classe base de jogador representa um modelo genérico
Herança: Armador, Ala e Pivô herdam de Jogador
Polimorfismo: jogadores possuem comportamentos e estatísticas diferentes
Encapsulamento: atributos protegidos dentro das classes
Composição: técnico gerencia uma lista de jogadores
Modularização: código separado em diferentes arquivos
🏀 Funcionalidades
Criação de jogadores por posição
Montagem de times com técnico
Validação de regras do time
Simulação de partida em 4 quartos
Pontuação dinâmica (2 e 3 pontos)
Estatísticas individuais (pontos, rebotes, assistências, tocos)
Cálculo automático do placar final
Definição do vencedor
Destaque do melhor jogador da partida
🧱 Estrutura do Projeto
Guia5/
├── src/
│   ├── jogador.py
│   ├── armador.py
│   ├── ala.py
│   ├── pivo.py
│   ├── tecnico.py
│   └── partida.py
├── tests/
├── main.py
├── requirements.txt
└── README.md
⚙️ Regras do Sistema
Cada time deve ter exatamente 5 jogadores
Cada time deve conter:
1 Armador
1 Ala
1 Pivô (no mínimo)
Não é possível iniciar a partida com time inválido
O técnico é responsável por gerenciar os jogadores do time
🏀 Como executar o projeto
1. Pré-requisitos
Python 3.10 ou superior
pip atualizado
2. Criar ambiente virtual
python -m venv .venv
3. Ativar ambiente

Windows:

.\.venv\Scripts\activate

Linux/Mac:

source .venv/bin/activate
4. Instalar dependências
pip install -r requirements.txt
5. Executar o sistema
python main.py
🏀 O que acontece ao executar

Ao rodar o programa:

Dois times são carregados
Validação de regras é aplicada
A partida é iniciada automaticamente
O jogo é dividido em 4 quartos
Jogadores realizam ações aleatórias
Pontos são gerados dinamicamente
Estatísticas são atualizadas em tempo real
O placar final é calculado
O vencedor é exibido
O melhor jogador da partida é destacado
🧪 Rodando testes
pytest -v
🎯 Objetivo do projeto

Aplicar conceitos de Programação Orientada a Objetos na prática através de um sistema modular, funcional e extensível de simulação esportiva, demonstrando organização, lógica e boas práticas de desenvolvimento.

👨‍💻 Conclusão

O sistema simula uma partida de basquete completa utilizando estruturas de POO, com validações reais de regras do jogo, organização modular e possibilidade de extensão para futuras melhorias como campeonatos, rankings e substituições.

# UML do projeto - Sistema de Gestão e Simulação de Partidas de Basquete
#
# class Jogador:
#   - nome: str
#   - numero: int
#   - pontos: int
#   + marcar_pontos(qtd: int)
#   + get_nome(): str
#   + get_numero(): int
#   + get_pontos(): int
#
# class Armador:
#   - assistencias: int
#   + registrar_assistencia(qtd: int)
#   + get_assistencias(): int
#
# class Ala:
#   - rebotes: int
#   + registrar_rebote(qtd: int)
#   + get_rebotes(): int
#
# class Pivo:
#   - rebotes: int
#   - tocos: int
#   + registrar_rebote(qtd: int)
#   + registrar_toco(qtd: int)
#   + get_rebotes(): int
#   + get_tocos(): int
#
# class Tecnico:
#   - nome: str
#   - registro: str
#   - jogadores: list
#   + adicionar_jogador(jogador)
#   + listar_jogadores(): list
#
# class Partida:
#   - placar_a: int
#   - placar_b: int
#   + simular()
#   + _resultado_final()
#
# HERANÇA:
# Jogador -> Armador
# Jogador -> Ala
# Jogador -> Pivo
#
# COMPOSIÇÃO:
# Tecnico 1 --> * Jogador
#
# ASSOCIAÇÃO:
# Partida --> Tecnico

## UML do Projeto

![UML](UML.png)