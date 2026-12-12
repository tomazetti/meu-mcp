# Contratos e diagnóstico

Descobrir o esquema real do cliente. A versão 0.7.0 mantém as 15 ferramentas. O template online pode usar lista exata ou política HTTPS pública, conforme ativação local.

| Ferramenta | Parâmetros principais |
| --- | --- |
| `system_status` | nenhum |
| `list_projects` | nenhum |
| `list_workspaces` | nenhum |
| `list_files` | workspace, path?, offset?, limit? |
| `read_file` | workspace, path, offset?, limit?, encoding? |
| `write_file` | workspace, path, content, expected_sha256? |
| `create_directory` | workspace, path |
| `submit_job` | project, recipe |
| `submit_docker_command` | project, template, argv, timeout? |
| `submit_native_job` | workspace, recipe |
| `submit_terminal_job` | workspace, argv, cwd?, timeout? |
| `submit_development_command` | argv, cwd?, timeout? |
| `job_status` | job_id |
| `job_logs` | job_id, offset?, limit? |
| `cancel_job` | job_id |

## Exemplos de verificação inofensiva

Docker geral, quando habilitado:

```json
{"project":"general","template":"development","argv":["/usr/local/bin/python","-c","from pathlib import Path; assert Path('/workspace').is_dir(); print('GENERAL_OK')"],"timeout":30}
```

Docker HTTPS, somente se `general/development-online` estiver habilitado e `pypi.org` constar em `egress_hosts` ou `egress_policy` for `public_https`:

```json
{"project":"general","template":"development-online","argv":["/usr/local/bin/python","-c","import urllib.request; print(urllib.request.urlopen('https://pypi.org/simple/pip/',timeout=15).status)"],"timeout":30}
```

Os perfis Docker compartilham `/workspace`. O perfil online não autoriza rede arbitrária, credenciais, dados sensíveis ou acesso adicional ao host.

Desenvolvimento nativo, somente após ativação local confirmada:

```json
{"argv":["/bin/echo","MEU_MCP_NATIVE_OK"],"cwd":"","timeout":30}
```

O segundo exemplo deve retornar um job `queued`, sem aprovação individual, e finalizar com `succeeded` e código zero. A ferramenta de terminal anterior conserva a aprovação individual. Não inferir uma capacidade da existência do workspace ou de campos legados.

## Diagnóstico local

Em instalações existentes, o diretório técnico pode continuar `~/mcp-local`. Consultar `ctl.py status`, `ctl.py workspaces` e `ctl.py agent status worker` localmente quando necessário. O operador pode habilitar ou revogar o novo perfil exclusivamente pela CLI local; consultar a documentação da versão instalada. Um job nativo antigo pendente somente pode ser aprovado pelo operador após revisão com `ctl.py approve ID`.

Não confundir evidências de teste histórico com disponibilidade atual. Não assumir que ferramentas, dependências, Docker Desktop e rede estão disponíveis no perfil nativo. O nome visível do plugin deve ser Meu MCP; instalações anteriores podem conservar o identificador técnico MCP Local até a atualização do catálogo.
