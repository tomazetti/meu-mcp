# Atualização para a versão 0.4.0

A versão 0.4.0 mantém a fila SQLite, as autorizações e os 14 contratos MCP da versão anterior. Acrescenta o ambiente persistente `general/development`, independente de projeto, e melhora a reinicialização do worker durante a atualização.

## 1. Atualizar uma instalação 0.3.0

Pré-requisitos: sessão macOS ativa, Docker Desktop funcionando, Homebrew, instalação em `~/mcp-local` e ambiente virtual Python existente. Use a conta normal, sem sudo. Confirme a exclusividade de acesso ao aplicativo MCP antes de utilizar dados reais.

Faça backup do diretório de trabalho, da configuração privada e do código. Obtenha o código da versão 0.4.0 em um diretório separado, por exemplo:

```sh
git clone https://github.com/tomazetti/meu-mcp.git ~/Downloads/meu-mcp-0.4.0
sh "$HOME/Downloads/meu-mcp-0.4.0/upgrade.sh"
```

Utilize o código correspondente à versão 0.4.0, não uma revisão posterior sem verificar a compatibilidade. Se estiver utilizando um ZIP de distribuição, adapte o caminho ao diretório extraído.

O script valida a configuração existente, executa os testes, cria backup privado do código, interrompe o túnel, verifica a ausência de jobs ativos, descarrega o LaunchAgent e aguarda a liberação do lock. Em seguida instala o código, aguarda heartbeat novo e Docker disponível, executa o smoke MCP e reinicia o túnel. Em caso de falha durante a troca, tenta restaurar o backup e os serviços. Não substitui a configuração, apaga a fila ou aprova jobs nativos.

Jobs em `queued`, `running` ou `cleanup_pending` impedem a troca. Jobs em `pending_approval` não impedem a atualização, mas continuam sujeitos à política de aprovação.

```sh
cd ~/mcp-local
.venv/bin/python ctl.py status
.venv/bin/python ctl.py agent status worker
brew services list
curl -i http://127.0.0.1:8080/readyz
```

Confira a versão `0.4.0`, `worker_online: true` e `docker_ready: true`. Valide também uma chamada remota pelo cliente MCP. A instalação do LaunchAgent tornou-se idempotente. O comando `agent restart worker` permite recarregar o serviço quando não houver execução ativa.

## 2. Habilitar o ambiente geral

O upgrade não habilita acesso ao workspace automaticamente. Confirme localmente que somente você pode invocar o MCP. O servidor stdio não autentica cada usuário separadamente.

```sh
cd ~/mcp-local
.venv/bin/python ctl.py init-general --confirm-private-plugin
.venv/bin/python ctl.py verify-general
```

O primeiro comando cria `~/MCP-Local-Work` com permissões privadas (0700), habilita o workspace `general` e o template `general/development` com a imagem local imutável já aprovada. Não importa repositórios nem habilita comandos nativos avulsos. O segundo comando verifica a troca de arquivos com o host, a escrita e a leitura entre dois containers distintos e a remoção do arquivo de teste. O resultado esperado é `passed: true` e `MCP_LOCAL_GENERAL_PERSISTENCE_OK`.

```text
~/MCP-Local-Work/
    projeto-a/
    projeto-b/
    outros/
```

As subpastas são organizacionais, não fronteiras de segurança. O diretório é montado como `/workspace` nos jobs do ambiente geral. Armazene apenas cópias de trabalho revisadas, sem segredos ou dados pessoais. Não execute automaticamente no host scripts produzidos no Docker.

## 3. Usar o ambiente

Consulte `system_status` e `list_projects`. O template deve apresentar `allow_ad_hoc: true`, `approval_required: false`, `persistent_workspace: general` e `network: false`.

Exemplo de argumentos da ferramenta `submit_docker_command`:

```json
{
  "project": "general",
  "template": "development",
  "argv": ["/usr/local/bin/python", "-c", "from pathlib import Path; print(Path.cwd()); print('OK')"],
  "timeout": 60
}
```

O executável é absoluto dentro do container. O timeout máximo é 1.800 segundos. Confirme `succeeded`, código de saída 0 e logs. O template anterior `demo/python_smoke` continua efêmero.

Para preparar uma imagem com outras ferramentas, consulte [desenvolvimento e operação](development.md). A imagem opcional não foi homologada integralmente. Os jobs continuam offline e não herdam credenciais.

## 4. Limites e manutenção

O Docker executa como usuário não root, com sistema de arquivos raiz somente leitura, áreas temporárias e montagem fixa do diretório geral. Não recebe socket Docker, rede, credenciais herdadas nem montagens arbitrárias. O diretório persistente não possui quota própria e não há isolamento entre subpastas.

Os limites da versão incluem 16 jobs ativos, 500 registros, 128 KiB de log por job, 1 GiB de RAM, 1,5 CPUs, 128 processos e worker serial. A configuração permanece sob controle do operador local. Comandos nativos avulsos continuam exigindo aprovação por job, e o template geral não habilita terminal nativo.

Consulte os 14 contratos em [ferramentas](tools.md). O catálogo do cliente pode precisar de atualização. A leitura remota de arquivos apresentou retornos vazios anteriormente e ainda precisa de nova homologação do conector.

```sh
cd ~/mcp-local
.venv/bin/python ctl.py jobs
.venv/bin/python ctl.py audit
.venv/bin/python ctl.py inspect ID
.venv/bin/python ctl.py show ID
.venv/bin/python ctl.py logs ID
.venv/bin/python ctl.py validate-config
```

Revise um comando nativo antes de utilizar `ctl.py approve ID`. Para limpeza nativa interrompida, verifique os processos antes de `ctl.py ack-native-cleanup ID`. Utilize `ctl.py cancel ID` para cancelamento e `ctl.py prune --days 30` para remover registros finalizados antigos. Essas operações não removem o diretório persistente.

## 5. Validação e ressalvas

A versão passou em 61 testes unitários no Linux e no macOS Apple Silicon. A atualização original validou heartbeat, Docker, túnel, execução automática e persistência entre jobs. Não houve auditoria independente. A recuperação após reinicialização completa do Mac, a leitura remota e a imagem adicional continuam pendentes de validação.
