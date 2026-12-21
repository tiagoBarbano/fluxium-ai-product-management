# Documentação do Workspace

Este workspace segue o processo Specification-Driven Development (SDD) definido
em `AGENTS.md` e no kit canônico em `sdd/`.

## Estrutura

| Caminho | Conteúdo |
|---------|----------|
| `AGENTS.md` | Ponto de entrada comum dos assistentes de IA |
| `sdd/` | Kit canônico: processo (`sdd/core/`), workflows, agents, standards, schemas e scripts |
| `docs/domains/<dominio>/<feature>/` | Artefatos por funcionalidade: specification, analysis, implementation-plan, traceability e fontes |
| `docs/input/` | Fontes de entrada brutas (PDFs, imagens, requisitos) antes da triagem |
| `docs/plan/sdd-runs/` | Registros de execução SDD (`<run-id>.json`) |
| `docs/workspace/workspace-context.md` | Contexto geral do workspace e dos projetos |

## Fluxo de desenvolvimento

Toda nova funcionalidade segue o ciclo definido em `sdd/core/lifecycle.md`:
specification → analysis → implementation-plan → validação do plano →
implementação → testes → traceability → code review → pull request.

O status e as aprovações de cada entrega vivem no run SDD correspondente em
`docs/plan/sdd-runs/`, registrados via `python3 sdd/scripts/control.py` e
validados com `sdd/schemas/validate_run.py`.

A specification é a única fonte de verdade do funcional.