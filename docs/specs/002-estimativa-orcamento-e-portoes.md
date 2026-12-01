# Spec 002: Estimativa, orçamento e portões

Status: implementada (MVP 0.1) · ADRs: 0007, 0008

## Objetivo

Mostrar tempo, tokens e disco antes de cada job, pedir confirmação conforme o tamanho e controlar o consumo durante a execução.

## Benchmark da máquina

`visier doctor` roda um benchmark de cerca de 30 s com amostras embutidas e grava em `~/.visier/machine.json`:

- velocidade de transcrição por modelo (minutos de áudio por minuto de CPU);
- velocidade de decodificação e de cada encoder disponível (software e hardware);
- velocidade de render da HyperFrames por segundo de animação;
- RAM, núcleos, GPU e espaço livre.

## Modelo de estimativa de tokens

```
T_total ≈ T_fixo + T_transcrição × L + N_imagens × T_imagem + R × T_revisão
```

- `T_fixo`: instruções e skills carregadas (valor inicial 20k a 40k, calibrado).
- `T_transcrição`: tokens da transcrição compacta (≈ 200 a 300 por minuto de fala em português; medido no texto real quando já existe).
- `L`: fator de leitura (menor que 1 com map-reduce em vídeos longos).
- `T_imagem`: no Claude, ≈ largura × altura / 750 por imagem.
- `R`: rodadas de revisão previstas (padrão 2).

A estimativa é uma faixa (mínimo e máximo), nunca um número único. Valores em dinheiro só com preço configurado.

## Portões

| Nível | Gatilho (qualquer um) | Comportamento |
| --- | --- | --- |
| Verde | ≤ 15 min de entrada e ≤ 100k tokens | Executa e mostra a estimativa |
| Amarelo | 15 min a 2 h, ou 100k a 400k tokens | Pede confirmação |
| Vermelho | > 2 h, > 400k tokens, disco insuficiente ou hardware abaixo do perfil | Confirmação explícita e alternativas |

Alternativas no vermelho: só a fase local (padrão recomendado), escolher um trecho, perfil leve, cancelar. Limites configuráveis em `visier.config.json`.

## Orçamento durante o job

- `job.json` mantém, por etapa: estimado, consumido e status.
- O Produtor registra o consumo após cada subagente.
- Se o consumo acumulado passar 30% do estimado, o job pausa e pergunta.
- Cada etapa longa grava checkpoint; `visier resume <job>` continua da última etapa concluída.

## Calibração

Ao fim de cada job, o estimado e o real são gravados em `~/.visier/history.jsonl`. O estimador ajusta os coeficientes pela mediana dos últimos jobs da mesma categoria.

## Critérios de aceite

- `visier estimate` responde sem chamar nenhum modelo e sem processar o vídeo inteiro (só probe).
- Um arquivo de 8 h sempre cai no nível vermelho e mostra as alternativas.
- Interromper um job e rodar `visier resume` não refaz etapas concluídas.

## Questões abertas

- Como obter o consumo real de tokens de cada subagente no Claude Code de forma confiável (estatísticas da sessão ou estimativa por tamanho de mensagem).

## Implementação (0.1)

Implementada em `estimate.py`, `machine.py` e `job.py` (`visier doctor`, `estimate`, `approve`, `tokens`, `resume`). Coeficientes iniciais documentados no código; calibração pela mediana do histórico. Em aberto: o Claude Code não expõe ao agente o consumo exato de cada subagente; o Produtor registra o uso informado pela sessão ou uma estimativa pelo tamanho do que foi lido e escrito.
