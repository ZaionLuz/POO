🏀 Sistema de Gestão e Simulação de Partidas de Basquete (POO)
📌 Descrição

Sistema desenvolvido em Python que simula partidas de basquete entre dois times utilizando Programação Orientada a Objetos. O sistema cria jogadores de diferentes posições, organiza times com técnicos e simula uma partida completa em 4 quartos com ações dinâmicas e placar final.

🧠 Conceitos de Programação Orientada a Objetos

Este projeto aplica os principais pilares da POO:

Abstração: classe base Jogador representa um modelo genérico
Herança: Armador, Ala e Pivô herdam de Jogador
Polimorfismo: cada tipo de jogador possui estatísticas próprias
Encapsulamento: atributos privados acessados por métodos
Composição: Tecnico gerencia uma lista de jogadores
Modularização: código separado em diferentes arquivos
🏀 Funcionalidades
Criação de jogadores por posição
Formação de times com técnico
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
🏀 Simulação da Partida

A partida é dividida em 4 quartos, simulando um jogo real de basquete.

Em cada quarto:

Jogadores realizam ações aleatórias
Podem pontuar (2 ou 3 pontos)
Estatísticas são atualizadas dinamicamente

Ao final:

Placar total é calculado
Vencedor é definido
Melhor jogador da partida é exibido
⚙️ Como executar o projeto
1. Criar ambiente virtual
python -m venv .venv
2. Ativar ambiente (Windows)
.\.venv\Scripts\Activate.ps1
3. Instalar dependências
python -m pip install -r requirements.txt
4. Executar o sistema
python main.py
5. Rodar testes
python -m pytest -v
🧪 Testes

O projeto possui testes automatizados utilizando pytest, cobrindo:

Criação de jogadores
Funcionamento dos métodos
Estrutura dos times
Execução da partida
Validação de estatísticas
🧩 UML do Sistema
Jogador (abstract)
│
├── Armador
├── Ala
└── Pivô

Tecnico --> Jogador (1 para muitos)  
Partida --> Tecnico
🎯 Objetivo do Projeto

Aplicar conceitos de Programação Orientada a Objetos na prática através de um sistema funcional de simulação esportiva, demonstrando organização, modularização e lógica de software.

👨‍💻 Conclusão

O sistema simula uma partida de basquete de forma simplificada, mas estruturada, aplicando corretamente os conceitos fundamentais de POO em um projeto modular e extensível.