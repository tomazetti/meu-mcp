# Desenvolvimento e operação

## Estrutura do código

| Arquivo | Responsabilidade |
| --- | --- |
| `server.py` | Ferramentas do protocolo MCP |
| `core.py` | Fila persistente e validação de políticas |
| `worker.py` | Execução dos jobs Docker |
| `native.py` | Operações de arquivos e política nativa |
| `host_worker.py` | Execução de comandos nativos autorizados |
| `native_dev.py` | Perfil nativo automático opt-in em conta dedicada |
| `ctl.py` | CLI do operador local |
| `mcp-stdio` | Inicialização do servidor stdio com ambiente limpo |

A configuração privada e o estado SQLite ficam em `~/.mcp-local`, fora do repositório.

## Testes

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Os testes unitários usam diretórios temporários e simulam operações Docker e launchd quando apropriado. Não comprovam, isoladamente, que os serviços reais estão ativos. Execute com usuário não root. No macOS, utilize `smoke_mcp.py`, `ctl.py status` e `ctl.py verify-general` para testar a integração efetiva. Confirme uma chamada remota pelo túnel configurado.

## Imagem de desenvolvimento opcional

A imagem padrão é uma imagem Python local revisada e fixada por ID imutável. Para incluir Git, compiladores C/C++, Node.js e npm, revise o `Dockerfile.development` e construa a imagem localmente enquanto estiver conectado à internet. As versões das dependências variam conforme a imagem base e os repositórios de pacotes. Esse build opcional ainda não foi homologado integralmente nem auditado de forma independente. Os jobs continuam offline. Não coloque chaves ou dados privados na imagem.

```sh
cd ~/mcp-local
docker build -f Dockerfile.development -t meu-mcp-development:0.4.0 .
.venv/bin/python ctl.py init-general --confirm-private-plugin \
  --image "$(docker image inspect --format '{{.Id}}' meu-mcp-development:0.4.0)"
.venv/bin/python ctl.py verify-general
```

Coloque somente cópias de trabalho autorizadas em `~/MCP-Local-Work`. Dependências exigidas por jobs offline devem estar na imagem ou no workspace aprovado. Não execute automaticamente no host código produzido por jobs não confiáveis. Para tarefas que exijam rede ou APIs específicas do macOS, utilize o [perfil nativo dedicado](native-development.md) quando habilitado ou outra integração autorizada, sem desabilitar o isolamento do Docker.

## Operação local

```sh
cd ~/mcp-local
.venv/bin/python ctl.py status
.venv/bin/python ctl.py jobs
.venv/bin/python ctl.py audit
.venv/bin/python ctl.py validate-config
.venv/bin/python ctl.py agent status worker
brew services info openai/tools/tunnel-client
```

| Comando após `ctl.py` | Finalidade |
| --- | --- |
| `inspect ID` | Revisar a especificação do job |
| `show ID` | Consultar resultado |
| `logs ID` | Consultar logs |
| `cancel ID` | Cancelar job |
| `prune --days 30` | Remover registros finalizados antigos |
| `approve ID` | Revisar e aprovar um comando nativo específico |
| `init-native-development` | Ativar localmente o perfil da conta dedicada |
| `verify-native-development` | Verificar execução automática nativa |
| `revoke-native-development` | Revogar a autorização do perfil dedicado |

A aprovação exibe o executável e os argumentos e exige confirmação do ID. Nunca aprove sem compreender o efeito. Para jobs nativos com limpeza interrompida, verifique os processos localmente antes de usar `ack-native-cleanup ID`.

Se o worker estiver parado, inspecione jobs ativos e os logs sob `~/.mcp-local`. Use `ctl.py agent restart worker` quando for seguro. Se o túnel estiver ativo, mas não pronto, siga o diagnóstico oficial do cliente. Não inicie um segundo processo no mesmo túnel.

Para atualizar uma instalação anterior, consulte o [guia de atualização](upgrade-0.4.0.pt-BR.md). O script preserva fila e configuração, cria backup privado do código anterior e tenta restaurá-lo em caso de falha. Mantenha também backups próprios dos dados e da configuração local. Não publique esses backups.

## Limitações conhecidas e próximos passos

- Retestar a apresentação da leitura remota de arquivos pelo conector.
- Verificar recuperação após reinicialização completa do Mac e compatibilidade Intel e Apple Silicon separadamente.
- Melhorar a reprodutibilidade das dependências e homologar a imagem opcional de desenvolvimento.
- Adicionar testes de integração Docker em runner devidamente isolado, monitoramento de recursos e quota de disco.
- Avaliar outras plataformas e controle de acesso por cliente antes de qualquer utilização multiusuário.
