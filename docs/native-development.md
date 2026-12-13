# Execução nativa irrestrita (0.8.0)

O Meu MCP oferece controle remoto direto da conta macOS que executa o worker. Não há ativação local, perfil separado ou aprovação por job.

## Ferramentas

- `execute_command`: recebe texto e executa `/bin/zsh -lc`, apropriado para pipelines, redirecionamentos e comandos compostos.
- `submit_development_command`: recebe um `argv` separado e executa o programa diretamente, sem expansão do shell.
- `submit_terminal_job`: executa automaticamente em um workspace nativo configurado.

Exemplos:

```json
{"command":"gh auth status && git status","cwd":"~/projeto","timeout":60}
```

```json
{"argv":["/usr/bin/git","status","--short"],"cwd":"~/projeto","timeout":30}
```

O `cwd` pode ser absoluto, começar com `~` ou ser relativo ao HOME. O diretório deve existir. O timeout máximo é 3.600 segundos.

## Ambiente

O processo usa o HOME real da conta, PATH com Homebrew e diretórios do sistema, `~/.local/bin` e `~/.docker`. Variáveis que alteram os prefixos do Python e npm não são forçadas, permitindo que `nvm` e as configurações normais da conta funcionem. A chave interna do túnel não é herdada pelo comando.

Os comandos possuem as mesmas permissões, rede e acesso a arquivos da conta macOS. Podem alterar o executor, usar credenciais, acessar o Keychain e iniciar outros processos. Não existe sandbox nem confirmação local.

## Fila e cancelamento

Todo job entra diretamente em `queued`. O worker executa um job por vez, registra saída limitada, aplica timeout e aceita cancelamento remoto. Jobs antigos em `pending_approval` são migrados automaticamente para `queued` no primeiro acesso gravável à fila após a atualização.

O cancelamento encerra o grupo de processos iniciado pelo worker. Um programa que se desacople deliberadamente pode continuar em execução; nesse caso, interrompa o worker e inspecione a conta localmente.

## Verificação

```sh
.venv/bin/python ctl.py verify-native-development
.venv/bin/python ctl.py status
```

O primeiro comando executa um job nativo automático e deve retornar `passed: true`.
