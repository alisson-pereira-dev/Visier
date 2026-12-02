# Spec 017 — Regras de ofício (knowledge/rules.yaml)

Status: proposta · Fase 1 do plano 0.2 · Depende de: nada · Habilita: 018 (verificação visual), 019 (fábrica de templates)

## Problema

No teste real (2026-12-02) as skills diziam *o que é* bom design, mas nenhum agente tinha como provar que tinha feito. Resultado: textos desalinhados, legenda em cima da tela final, cor errada, palavra solta — e ninguém pegou.

## Solução em uma frase

Cada princípio de ofício vira uma **regra numerada** com parâmetros e um jeito de checar; motor, templates, skills, agentes e revisor passam a falar a mesma língua: o ID da regra.

## Onde a regra vive e quem a usa

| Camada | O que faz com a regra | Exemplo com `LAY-AXIS-01` |
| --- | --- | --- |
| `knowledge/rules.yaml` | Fonte única: texto, números, tipo de checagem, dono | `tolerance_px: 12` |
| Motor (`visier qa --visual`) | Implementa as regras `check: machine` lendo os `params` | mede o centro de cada caixa de texto renderizada; diferença > 12 px = erro |
| Tokens (`motion/tokens.js`, `brand.json`) | Implementa as regras `check: token` por construção | templates só usam `ease.out`, nunca uma curva solta |
| Skills (`.claude/skills/craft-*`) | Explicam o porquê e listam as regras daquela área | `craft-layout` cita `LAY-*` e tem o checklist |
| Agentes | Fazem e entregam um relatório por ID | art-director: `LAY-AXIS-01 ok` |
| Revisor | Pontua a rubrica a partir dos IDs | layout = média de `LAY-*` |
| Studio | Mostra cada falha como marcador na régua | clique em 0:07 → `LAY-FACE-01` |

Nenhum número aparece duas vezes. Mudar uma regra = editar `rules.yaml`; motor e skills leem dali.

## Três tipos de checagem

1. **machine** — o motor mede em quadros renderizados ou na timeline. Sem tokens. Saída em JSON: `{rule, severity, at, element, measured, expected, fix_owner}`.
2. **agent** — o especialista olha a folha de contato (`visier look`) e responde a pergunta da regra com `ok`, `fail` ou `n/a` + o tempo + uma frase.
3. **token** — impossível violar: o validador de template (`visier template validate`) recusa curva, duração ou cor fora dos tokens.

## Formato obrigatório da entrega de cada especialista

Arquivo `jobs/<job>/reports/<agente>.vN.json`, curto:

```json
{
  "agent": "art-director",
  "version": 6,
  "machine": "qa/visual.v6.json",
  "agent_checks": [
    {"rule": "MOT-HERO-01", "result": "ok"},
    {"rule": "LAY-GROUP-01", "result": "fail", "at": "0:21", "note": "título e subtítulo da tela final entram separados", "fixed_in": 7}
  ],
  "waivers": [
    {"rule": "EDT-PACE-01", "at": "0:04-0:09", "why": "fala emocional, corte quebraria o momento (EDT-MURCH-01)"}
  ]
}
```

- Regra `error` falhando = não entrega. Volta para o dono (até 3 voltas; na 4.ª pergunta ao usuário).
- Regra `warn` falhando = só entrega com `waiver` justificado por outra regra de prioridade maior.

## Formato de skill de ofício (todas as `craft-*`)

Cada SKILL.md passa a ter exatamente estas seções, em inglês, com no máximo ~150 linhas:

1. **Rules you own** — tabela `id · rule · check` gerada de `rules.yaml` (script `tools/make_skills_rules.py`; não editar à mão).
2. **How to apply** — o raciocínio do ofício em passos curtos, citando IDs (ex.: "decida o eixo antes do primeiro elemento — LAY-AXIS-01").
3. **Good / bad** — 2 ou 3 pares de exemplos concretos (descrição de quadro, não teoria).
4. **Checklist** — as regras `agent` em forma de pergunta de sim/não, para responder olhando a folha de contato.
5. **Report** — o JSON acima.

## Rubrica do revisor (0–10)

Sete notas, uma por área: hook, editing, type+captions, layout, motion, color, sound.
- Começa em 10; cada `error` aberto: −3; cada `warn` sem waiver: −1; piso 0.
- O revisor acrescenta uma nota de "gosto" (0–10) com uma frase, separada — é a única parte subjetiva e fica visível como tal.

## Comandos

- `visier rules` — lista as regras (filtra por `--area`, `--owner`, `--check`).
- `visier rules show LAY-AXIS-01` — texto, parâmetros, fonte.
- `visier qa <job> --visual` — roda todas as `machine` e escreve `qa/visual.vN.json`.
- `visier look <job> --moments` — folha de contato com grid, área segura e caixas de rosto desenhados (só para o agente).

## Fora do escopo desta spec

Fábrica de templates (019), novo Studio (020), modo criar do zero. Esta spec entrega a língua comum; as outras a usam.

## Critério de pronto

- `rules.yaml` validado por schema na CI; IDs únicos; toda regra tem `source`.
- As 19 regras `machine` implementadas, cada uma com teste que falha num quadro ruim e passa num bom.
- As 3 regras `token` aplicadas pelo validador de template.
- As 7 skills `craft-*` reescritas no formato acima, com a tabela gerada.
- Rodando o job do teste de 2026-12-02 (v5), o QA visual acusa no mínimo: `LAY-AXIS-01`, `LAY-FACE-01`, `CAP-BREAK-01`, `CAP-DUP-01`, `TYP-MIN-01`, `COL-BRAND-01`. (Se não acusar, a regra está mal implementada.)
