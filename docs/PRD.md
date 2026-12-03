# PRD: Visier

Versão 0.1 · 01/12/2026 · Status: aprovado; MVP 0.1 implementado (ver `docs/REPORT-0.1.md`)

## 1. Visão geral

O Visier é um kit open source (MIT) que transforma um agente de código numa equipe de edição de vídeo. Um orquestrador, o Produtor, coordena subagentes técnicos e uma equipe criativa (diretor, roteirista, diretor de arte, planejador viral e revisor), apoiados em skills densas e num motor local otimizado.

O usuário coloca vídeos brutos, legendas e roteiros em `workspace/input/`, seus materiais em `workspace/assets/`, e recebe vídeos editados em `workspace/output/`. Tudo roda num PC comum, sem nuvem e sem custo além da assinatura do agente que o usuário já tem.

O foco do MVP é vídeo falado (talking head, podcast, aula, live) transformado em cortes verticais e horizontais prontos para publicar.

## 2. Problema

- Editar vídeo falado para redes sociais é repetitivo e caro: cortar silêncios, achar os melhores trechos, legendar, reenquadrar, animar textos.
- Agentes de código já conseguem editar vídeo com FFmpeg, mas as soluções atuais são scripts soltos: sem plano verificável, sem controle de custo, sem regras de layout e sem revisão.
- Ferramentas de motion para vídeo com IA (como a Remotion) têm licenças pagas para empresas, e templates de After Effects exigem software caro.

## 3. Objetivos

1. Entregar vídeos editados com qualidade profissional a partir de vídeo falado, com o mínimo de intervenção humana.
2. Tornar cada decisão verificável: plano declarativo (`timeline.json`), evidências de QA e versões comparáveis.
3. Tornar o custo previsível: estimativa de tempo, tokens e disco antes de cada job, com portões de confirmação.
4. Rodar em qualquer PC atual, com perfis de hardware automáticos.
5. Garantir legibilidade e qualidade visual por regras de grid e layout aplicadas pelo motor, não pelo LLM.
6. Ser fácil de instalar, entender e estender pela comunidade.

## 4. Não objetivos do MVP

- Editor de timeline interativo completo (o Visier Studio é de acompanhamento; ajustes leves vêm na fase 3).
- Geração de vídeo por IA (texto para vídeo).
- Processamento em nuvem ou multiusuário.
- Edição de conteúdo não falado com julgamento estético fino (clipes de ação, videoclipes sincronizados com música).
- Garantia de viralização. O planejador viral usa heurísticas com fonte.

## 5. Público

- Criadores de conteúdo que gravam vídeo falado e publicam em várias plataformas.
- Pequenas equipes e agências que querem padronizar cortes, legendas e identidade visual.
- Desenvolvedores e motion designers que querem estender o kit com skills e templates.

## 6. Escopo do MVP

- Workspace com entradas multimodais (vídeo, legenda, roteiro, separados ou em pacote).
- Estimativa e portões de confirmação.
- Fase local de ingestão e análise sem tokens.
- Equipe de 14 agentes no Claude Code, coordenada pelo Produtor.
- `timeline.json` com schema validado como único caminho para o render.
- Corte (silêncio, jump cuts, vícios de fala, edição pela transcrição, melhor tomada a partir do roteiro).
- Reenquadramento 16:9 para 9:16 com rastreio de rosto, keyframes de câmera com easing.
- Legendas ASS com presets e karaokê palavra a palavra.
- Motion graphics e templates na HyperFrames, com GSAP ou Anime.js.
- Sistema de layout por slots e validador de legibilidade.
- Catálogo de assets com alertas de formato e licença.
- Áudio: loudness por plataforma, ducking, limpeza.
- Render de preview em proxy e final com aceleração de hardware; versões.
- Revisão técnica e narrativa com ciclo limitado.
- Visier Studio v1: acompanhamento do job e biblioteca do workspace, somente leitura.
- CLI `visier` e slash commands.
- Perfil do canal.

## 7. Fluxo principal

1. O usuário coloca o material em `workspace/input/` e pede a edição (slash command ou linguagem natural).
2. O Produtor roda `visier estimate` e mostra tempo, tokens e disco. Acima do nível verde, pede confirmação.
3. O Ingestor roda a fase local: probe, proxy, transcrição (ou alinhamento da legenda fornecida), cenas, silêncio, loudness, rostos.
4. O Analista de conteúdo produz o mapa de destaques.
5. Diretor, Diretor de arte, Roteirista e Planejador viral definem intenção, estilo, narrativa e estratégia.
6. Editor, Motion designer, Legendador, Sonoplasta e Curador de B-roll escrevem a `timeline.json`.
7. O Renderizador valida a timeline e gera o preview em proxy.
8. O Revisor confere com evidências. Reprovação volta ao agente dono da etapa (até 2 rodadas).
9. O Renderizador gera o final em `workspace/output/` como uma nova versão.

O usuário acompanha tudo pelo Visier Studio.

## 8. Requisitos funcionais

| ID | Requisito | Spec |
| --- | --- | --- |
| RF-001 | Workspace com `input/`, `assets/`, `jobs/` e `output/`, com originais somente leitura | 001 |
| RF-002 | Entradas multimodais: vídeo, legenda (SRT, VTT, ASS) e roteiro (TXT, MD, DOCX, PDF), separados ou agrupados por pasta ou nome base | 001 |
| RF-003 | Modo de pré-produção quando há só roteiro: plano de gravação e lista de B-roll | 001 |
| RF-004 | Estimativa de tempo, tokens e disco antes de cada job, baseada no benchmark da máquina | 002 |
| RF-005 | Portões verde, amarelo e vermelho, com alternativas mais baratas no vermelho | 002 |
| RF-006 | Orçamento por job com livro-caixa e pausa quando o consumo passar 30% do estimado | 002 |
| RF-007 | `timeline.json` validada por schema como único caminho para o render | 003 |
| RF-008 | Ingestão local: probe, normalização de VFR, proxies, transcrição palavra a palavra, cenas, silêncio, loudness, rostos | 004 |
| RF-009 | Uso de legenda fornecida como transcrição após alinhamento, pulando a transcrição completa | 004 |
| RF-010 | Equipe de 14 agentes com responsabilidades, entradas e saídas definidas | 005 |
| RF-011 | Ciclo de revisão limitado, com devolução ao agente dono e escalonamento ao usuário | 005 |
| RF-012 | Corte de silêncio, jump cuts, remoção de vícios de fala e edição pela transcrição | 006 |
| RF-013 | Seleção da melhor tomada comparando roteiro e fala | 006 |
| RF-014 | Reenquadramento com rastreio de rosto e keyframes de câmera com easing | 006 |
| RF-015 | Legendas ASS com presets por plataforma e karaokê palavra a palavra | 007 |
| RF-016 | Motion graphics na HyperFrames, com GSAP ou Anime.js escolhido pelo Produtor | 008 |
| RF-017 | Templates parametrizáveis, responsivos a 9:16, 1:1 e 16:9, que leem brand kit e grid | 008 |
| RF-018 | Sistema de layout por slots nomeados e validador de legibilidade no QA | 009 |
| RF-019 | Catálogo de assets com alertas de formato, qualidade e licença, e correção não destrutiva | 010 |
| RF-020 | Áudio: loudness por plataforma, ducking, redução de ruído, crossfades | 011 |
| RF-021 | Render de preview em proxy e final com aceleração de hardware detectada | 012 |
| RF-022 | QA automático técnico e de layout, com evidências por timecode | 012 |
| RF-023 | Versões de render com diferença de timeline | 012 |
| RF-024 | Visier Studio: acompanhamento do job e biblioteca de vídeos, assets, transcrições, legendas e roteiros | 013 |
| RF-025 | CLI `visier` com install, doctor, estimate, ingest, render, studio, assets, template, status, resume e update | 014 |
| RF-026 | Slash commands para edições específicas | 014 |
| RF-027 | Retomada de jobs a partir de checkpoints | 002, 014 |
| RF-028 | Perfil do canal com estilo aprovado reaproveitado entre vídeos | 005 |
| RF-029 | Skills criadas pelo processo de levantamento, adoção ou pesquisa com fontes | 015 |
| RF-030 | Instalação idempotente: verifica antes de instalar, preserva arquivos editados, `--check` e `--force` | 016 |
| RF-031 | Regras de ofício numeradas em `knowledge/rules.yaml`, validadas por schema, com checagem `machine`, `agent` ou `token`, citadas por IDs em skills, agentes e QA | 017 |

## 9. Requisitos não funcionais

| ID | Requisito |
| --- | --- |
| RNF-001 | Roda em Windows 10+, macOS 13+ e Linux, com Python 3.11+. Node 22+ só é exigido para motion graphics |
| RNF-002 | Perfis de hardware leve, padrão e completo, escolhidos pelo `visier doctor` |
| RNF-003 | Fase local sem tokens e sem rede, exceto download inicial de modelos |
| RNF-004 | Sem telemetria. Nenhum dado sai da máquina sem integração ativada pelo usuário |
| RNF-005 | Render determinístico: mesma timeline e mesmos assets geram o mesmo vídeo |
| RNF-006 | Uma única codificação final; intermediários sem perda ou em proxy |
| RNF-007 | Núcleo só com dependências MIT, BSD, Apache ou LGPL; FFmpeg não embutido |
| RNF-008 | Toda etapa longa mostra progresso e tempo restante e grava checkpoint |
| RNF-009 | Erros mostram causa e correção sugerida, sem stack trace por padrão |
| RNF-010 | Skills em inglês; documentação também em português |

## 10. Métricas do MVP (metas a calibrar no benchmark)

- Um talking head de 5 min vira um reel pronto em até 10 min numa máquina de referência modesta (4 núcleos, 8 GB, sem GPU dedicada).
- Consumo real de tokens dentro de ±30% do estimado em 80% dos jobs.
- Zero violações do validador de layout nos vídeos entregues.
- Aprovação do Revisor em até 2 rodadas em 90% dos jobs.
- Instalação completa com um comando em menos de 10 min numa conexão comum.

## 11. Fases

| Fase | Entrega |
| --- | --- |
| 0. Fundação | PRD, ADRs, specs, schema da `timeline.json`, levantamento e skills de ferramenta, benchmark de referência |
| 1. MVP | Escopo da seção 6 |
| 2. Expansão | Cor e LUTs, 3D com Three.js, clipes em lote de lives longas, fila, tradução de legendas, thumbnails, export OpenTimelineIO, portões pelo Studio |
| 3. Maturidade | Ajustes leves no Studio, outros agentes (Codex, Cursor, Gemini CLI), narração sintética local, catálogo comunitário de templates |

## 12. Riscos principais

| Risco | Mitigação |
| --- | --- |
| Escopo excessivo | MVP restrito a vídeo falado; fases com critérios de saída |
| HyperFrames recente; saída com alpha não confirmada | Versão fixada; teste de alpha na fase 0; plano B de compor o vídeo dentro do HTML (ADR 0002) |
| Licença da GSAP proprietária | Anime.js sempre disponível; GSAP instalada via npm, nunca copiada (ADR 0005) |
| Estimativas imprecisas | Benchmark local e recalibração com o histórico de jobs |
| Julgamento criativo limitado do LLM | Foco em vídeo falado, revisor com evidências, portões humanos opcionais |

## 13. Specs

- [001 Workspace e entradas](specs/001-workspace-e-entradas.md)
- [002 Estimativa, orçamento e portões](specs/002-estimativa-orcamento-e-portoes.md)
- [003 Timeline](specs/003-timeline.md)
- [004 Ingestão e análise](specs/004-ingestao-e-analise.md)
- [005 Equipe de agentes e orquestração](specs/005-equipe-de-agentes-e-orquestracao.md)
- [006 Corte, montagem e reenquadramento](specs/006-corte-montagem-e-reenquadramento.md)
- [007 Legendas](specs/007-legendas.md)
- [008 Motion graphics e templates](specs/008-motion-e-templates.md)
- [009 Sistema de layout](specs/009-sistema-de-layout.md)
- [010 Assets](specs/010-assets.md)
- [011 Áudio](specs/011-audio.md)
- [012 Render, exportação e QA](specs/012-render-exportacao-e-qa.md)
- [013 Visier Studio](specs/013-visier-studio.md)
- [014 CLI, instalação e comandos](specs/014-cli-instalacao-e-comandos.md)
- [015 Skills: levantamento, pesquisa e governança](specs/015-skills.md)
- [016 Instalação idempotente](specs/016-instalacao-idempotente.md)
- [017 Regras de ofício](specs/017-regras-de-oficio.md)

## 14. ADRs

- [0001 Motor em Python sobre FFmpeg](adrs/0001-motor-python-ffmpeg.md)
- [0002 Render híbrido: FFmpeg para o vídeo, HyperFrames para o motion](adrs/0002-render-hibrido.md)
- [0003 Timeline declarativa como contrato central](adrs/0003-timeline-declarativa.md)
- [0004 Claude Code primeiro, com o Produtor como sessão principal](adrs/0004-claude-code-e-produtor.md)
- [0005 GSAP e Anime.js, com escolha por projeto](adrs/0005-gsap-e-animejs.md)
- [0006 Política de licenças](adrs/0006-politica-de-licencas.md)
- [0007 Economia de tokens: o LLM não assiste ao vídeo](adrs/0007-economia-de-tokens.md)
- [0008 Estimativa e portões de confirmação](adrs/0008-estimativa-e-portoes.md)
- [0009 Layout por slots nomeados](adrs/0009-layout-por-slots.md)
- [0010 Skills: adotar, adaptar ou criar](adrs/0010-skills-adotar-adaptar-criar.md)
- [0011 Visier Studio como visualizador web local](adrs/0011-visier-studio.md)
- [0012 Execução local e originais somente leitura](adrs/0012-local-e-somente-leitura.md)
- [0013 Entradas multimodais](adrs/0013-entradas-multimodais.md)

## 15. Origem

Este PRD deriva do documento de conceito do Visier (01/12/2026) e segue a organização do projeto Open Fusion (PRD, specs numeradas, ADRs e `AGENTS.md`).
