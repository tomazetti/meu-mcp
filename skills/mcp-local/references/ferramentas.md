# Contratos de referência

Consultar o esquema real exposto pelo cliente antes da chamada. O inventário da versão 0.4.0 possui 14 ferramentas. A descrição não concede autorização.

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
| `job_status` | job_id |
| `job_logs` | job_id, offset?, limit? |
| `cancel_job` | job_id |

## Ambiente geral persistente

| Parâmetro | Valor padrão quando habilitado |
| --- | --- |
| project | general |
| template | development |
| workspace | general |
| Caminho no host | ~/MCP-Local-Work |
| Caminho e diretório inicial no container | /workspace |
| allow_ad_hoc | true |
| approval_required | false |
| persistent_workspace | general |
| network | false |
| Timeout máximo | 1800 segundos |

Exemplo sem alteração de arquivos existentes:

```json
{"project":"general","template":"development","argv":["/usr/local/bin/python","-c","from pathlib import Path; assert Path('/workspace').is_dir(); print('MCP_LOCAL_GENERAL_OK')"],"timeout":60}
```

Usar `job_status` e `job_logs` para verificar o ID retornado. Cada job recebe um novo container. Somente o workspace persiste. O ambiente padrão possui Python. Não presumir outras ferramentas.

Na versão 0.4.0, os limites incluem 1 GiB de RAM, 1,5 CPUs, 128 processos, 128 KiB de logs e 16 jobs ativos. O worker executa serialmente. O armazenamento persistente não tem quota própria. O sistema de arquivos raiz é somente leitura, com exceção do workspace e das áreas temporárias previstas.

## Comando efêmero

Se habilitado, `demo/python_smoke` atende comandos independentes de arquivos persistentes:

```json
{"project":"demo","template":"python_smoke","argv":["/usr/local/bin/python","-c","assert sum(range(1, 101)) == 5050; print('MCP_LOCAL_AUTO_OK')"],"timeout":30}
```

Os comandos Docker usam executável absoluto. Os argumentos aceitam até 64 strings de até 4096 caracteres cada, sem NUL. O timeout deve ser inteiro positivo, limitado pelo template. A imagem e o isolamento são definidos pela configuração local.

## Diagnóstico

Quando necessária, a intervenção do operador pode ser feita no Mac em `~/mcp-local` com `.venv/bin/python ctl.py status`, `.venv/bin/python ctl.py agent status worker`, `brew services list` e `curl -i http://127.0.0.1:8080/readyz`. O loopback do Mac não é o loopback do ambiente remoto.

Para job nativo pendente, orientar o operador a revisar `.venv/bin/python ctl.py approve ID_DO_JOB` e confirmar o identificador somente se compreender e autorizar a operação.

A versão 0.4.0 foi validada com 61 testes unitários, execução remota e persistência no macOS Apple Silicon. A leitura remota por certos conectores e a inicialização após reiniciar completamente o Mac ainda precisam de validação adicional. Não tratar evidências históricas como prova de disponibilidade atual.
