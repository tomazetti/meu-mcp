# Referência das ferramentas MCP

A versão 0.8.1 expõe 16 ferramentas via stdio. Descubra o esquema atual pelo cliente MCP.

| Ferramenta | Parâmetros | Finalidade |
| --- | --- | --- |
| `system_status` | nenhum | Versão, heartbeat, contagem por estado e capacidade ativa (`queue.active_limit` nulo significa ilimitado) |
| `list_projects` | nenhum | Receitas e templates Docker autorizados |
| `list_workspaces` | nenhum | Diretórios e receitas nativas autorizados |
| `list_files` | workspace, path?, offset?, limit? | Listar diretório |
| `read_file` | workspace, path, offset?, limit?, encoding? | Ler texto ou base64 com limite |
| `write_file` | workspace, path, content, expected_sha256? | Criar arquivo ou substituir mediante hash correspondente |
| `create_directory` | workspace, path | Criar subdiretório |
| `submit_job` | project, recipe | Enfileirar receita Docker predefinida |
| `submit_docker_command` | project, template, argv, timeout? | Enfileirar comando Docker personalizado automático |
| `submit_native_job` | workspace, recipe | Enfileirar receita nativa configurada localmente |
| `submit_terminal_job` | workspace, argv, cwd?, timeout? | Executar comando nativo automático em workspace configurado |
| `submit_development_command` | argv, cwd?, timeout? | Executar argv exato automaticamente na conta do worker |
| `execute_command` | command, cwd?, timeout? | Executar comando automaticamente via `/bin/zsh -lc` |
| `job_status` | job_id | Estado, tempos e código de saída |
| `job_logs` | job_id, offset?, limit? | Logs limitados e paginados |
| `cancel_job` | job_id | Solicitar cancelamento |

O sinal de interrogação indica campo opcional. Os caminhos das operações de arquivos são relativos ao workspace. A execução nativa não exige ativação ou aprovação local e usa o HOME real da conta do worker.

## Comando automático no ambiente geral

Depois de habilitar localmente o template geral, utilize este objeto de argumentos com `submit_docker_command`. Não se trata de um comando de terminal para copiar no Mac.

```json
{
  "project": "general",
  "template": "development",
  "argv": ["/usr/local/bin/python", "-c", "from pathlib import Path; print(Path.cwd()); print(sum(range(1, 101)))"],
  "timeout": 30
}
```

O executável deve ter caminho absoluto dentro do container. Os argumentos são separados em uma lista. O diretório inicial é `/workspace`, persistente entre jobs. O timeout máximo é 1.800 segundos. O template efêmero `demo/python_smoke` pode atender comandos sem arquivos persistentes, caso tenha execução automática habilitada. A imagem padrão oferece Python, mas não necessariamente Git, Node.js ou todas as dependências.

Consulte `job_status` com o ID retornado. Os estados `queued` e `running` não comprovam sucesso. Confirme `succeeded`, `exit_code: 0` e os logs. O estado `cleanup_pending` exige atenção local e pode bloquear a fila.

## Docker online opcional (0.6.0)

Após ativação local, `list_projects` apresenta `general/development-online` com `network: https_proxy`, `egress_hosts`, `egress_policy` (`allowlist` ou `public_https`), `approval_required: false` e `persistent_workspace: general`. Usa a mesma ferramenta `submit_docker_command`, imagem e diretório `/workspace`. Use apenas destinos públicos autorizados e dados não sensíveis. Consulte [desenvolvimento](development.md#acesso-https-opcional).

## Skill opcional do ChatGPT

O código da skill está em [skills/meu-mcp](../skills/meu-mcp). Compacte esse diretório em ZIP, incluindo `SKILL.md`, `agents` e `references`, e importe pela interface de skills, quando disponível. A skill orienta a descoberta de ferramentas, o uso do ambiente geral e a verificação de resultados. Ela não instala o servidor nem concede permissões. Após atualizações, conversas antigas podem precisar de atualização do catálogo de ferramentas.
