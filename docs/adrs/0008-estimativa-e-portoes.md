# ADR 0008: Estimativa e portões de confirmação

Status: proposto · Data: 01/12/2026

## Decisão

- Todo job começa com `visier estimate`, que não gasta tokens.
- A estimativa de tempo usa a velocidade medida pelo `visier doctor` na própria máquina, não números fixos.
- A estimativa de tokens segue o modelo da spec 002 e é recalibrada com o histórico de jobs.
- Três níveis, configuráveis:
  - **Verde** (até 15 min de entrada e até 100k tokens): executa e mostra a estimativa.
  - **Amarelo** (15 min a 2 h, ou 100k a 400k tokens): pede confirmação.
  - **Vermelho** (mais de 2 h, mais de 400k tokens, disco insuficiente ou hardware abaixo do perfil): exige confirmação explícita e oferece alternativas mais baratas, sendo a padrão rodar só a fase local.
- Durante o job, o Produtor mantém um livro-caixa em `job.json` e pausa se o consumo real passar 30% do estimado.
- Valores em dinheiro só aparecem se o usuário configurar preço por token.

## Consequências

- Nenhum usuário é surpreendido por um job de horas ou por esgotar o limite do plano.
- As faixas iniciais são palpites documentados e serão ajustadas com os benchmarks da fase 0.
