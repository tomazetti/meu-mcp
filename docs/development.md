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
| `egress_proxy.py` | Proxy HTTPS CONNECT com lista local de endpoints autorizados |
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

A imagem padrão é uma imagem Python local revisada e fixada por ID imutável. Para incluir Git, compiladores C/C++, Node.js, npm e PostgreSQL 17, revise o `Dockerfile.development` e construa a imagem localmente enquanto estiver conectado à internet. As versões das dependências variam conforme a imagem base e os repositórios de pacotes. Esse build opcional foi validado em Apple Silicon com Python, Git, Node.js, npm, GCC e Make. Não há auditoria independente. Os jobs continuam offline por padrão. Não coloque chaves ou dados privados na imagem.

```sh
cd ~/mcp-local
docker build -f Dockerfile.development --build-arg DEV_UID="$(id -u)" --build-arg DEV_GID="$(id -g)" -t meu-mcp-development:0.7.0 .
.venv/bin/python ctl.py init-general --confirm-private-plugin \
  --image "$(docker image inspect --format '{{.Id}}' meu-mcp-development:0.7.0)"
.venv/bin/python ctl.py verify-general
```

Coloque somente cópias de trabalho autorizadas em `~/MCP-Local-Work`. Dependências exigidas por jobs offline devem estar na imagem ou no workspace aprovado. Não execute automaticamente no host código produzido por jobs não confiáveis. Para tarefas que exijam rede ou APIs específicas do macOS, utilize o [perfil nativo dedicado](native-development.md) quando habilitado ou outra integração autorizada, sem desabilitar o isolamento do Docker.

O PostgreSQL deve rodar dentro do próprio job, com dados e sockets em diretórios graváveis. O build mapeia UID/GID do operador, sem executar jobs como root. Para testes, inicialize com `initdb -D /workspace/projeto/pgdata` e use `pg_ctl` com socket em `/tmp` ou diretório gravável, porta local e log gravável. Finalize com `pg_ctl -D /workspace/projeto/pgdata -m fast -w stop` antes de encerrar o job. O servidor não continua rodando entre containers; somente dados e dependências no workspace persistem. Não use o banco de teste para dados de produção.

## Acesso HTTPS opcional

A partir da versão 0.6.0, o perfil `general/development-online` usa a mesma imagem e o mesmo `/workspace` de `general/development`, sem outra conta macOS. Requer Docker Engine 28 ou superior com gateway bridge isolado. A rede interna do job acessa um proxy efêmero; o proxy conecta a endpoints IPv4 públicos autorizados na porta 443. Não há portas publicadas, montagens de credenciais ou socket Docker no job ou no proxy. Consulte [segurança](../SECURITY.md) para limites do CONNECT e do isolamento. Não armazene segredos ou dados sensíveis no workspace compartilhado.

Após atualizar o servidor e confirmar que somente você pode invocar o MCP e que todos os arquivos do workspace podem ser usados por jobs online:

```sh
cd ~/mcp-local
.venv/bin/python ctl.py enable-online --confirm-private-plugin --confirm-shared-workspace
.venv/bin/python ctl.py verify-online
```

Na versão 0.7.0, para habilitar todos os destinos HTTPS públicos sem cadastro individual, revise o workspace e execute localmente:

```sh
.venv/bin/python ctl.py enable-online --confirm-private-plugin --confirm-shared-workspace --public-https
.venv/bin/python ctl.py verify-online
```

O modo `public_https` aceita nomes DNS públicos válidos com resolução IPv4 pública na porta 443, sem acesso direto a redes locais ou ao host. A lista anterior permanece ativa até alteração local explícita. A lista padrão inclui GitHub e endpoints de downloads, PyPI e pythonhosted, registry npm e nodejs.org. Se precisar de outra origem pública autorizada, a opção local repetível `--allow-host` substitui toda a lista padrão por nomes DNS exatos; use somente os destinos necessários. Consulte `ctl.py projects`. Cada ativação gera nova autorização, invalidando jobs online antigos ainda não iniciados. Para desabilitar: `.venv/bin/python ctl.py disable-online`. Cancele e inspecione jobs em execução separadamente.

Use `submit_docker_command` com `project: general` e `template: development-online` apenas para tarefas que precisam de rede. Para instalações persistentes de Python, use um ambiente virtual em `/workspace` ou `pip install --target` em uma subpasta de projeto; para npm, instale no diretório do projeto. O sistema raiz permanece somente leitura e não permite instalações administrativas. A rede externa exige clientes compatíveis com HTTPS_PROXY, como Git HTTPS, pip e npm. SSH, HTTP sem TLS, registros privados com credenciais e rede irrestrita não são habilitados. Use a variante offline quando a rede não for necessária.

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
