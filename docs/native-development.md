# Desenvolvimento nativo automático (0.5.0)

## Modelo de confiança

Este perfil é opcional e desabilitado por padrão. Não transforma a conta pessoal em um terminal remoto irrestrito. É destinado a uma **conta macOS padrão separada chamada `meumcp`**, com instalação própria do Meu MCP e conexão privada restrita ao operador. O código verifica a identidade da conta, o UID e a ausência de associação aos grupos administrativos. O operador deve ainda garantir que ela não tenha concessões sudo, credenciais pessoais, compartilhamentos amplos de disco ou acesso a serviços administrativos. Não use em um workspace compartilhado. Uma máquina virtual dedicada oferece isolamento adicional.

Comandos nativos são código executado com os privilégios reais dessa conta, com rede conforme a configuração do macOS. O diretório inicial e o HOME de desenvolvimento não são limites de segurança. A conta dedicada pode ler ou modificar seus próprios arquivos, inclusive estado, código e logs do executor. Não guarde segredos nessa conta, não herde credenciais da conta principal e restrinja o acesso à conexão. A revogação e a auditoria não constituem contenção de código malicioso. O usuário dedicado não deve ter permissões administrativas. Operações que precisem de sudo devem ser realizadas e revisadas pelo operador local, fora do MCP.

## Configuração local

1. No macOS, crie uma conta padrão separada, com nome curto `meumcp`. Não a torne administradora. Confirme as permissões dos demais diretórios, volumes compartilhados e serviços.
2. Inicie a sessão da conta dedicada e prepare nela o Python, o Docker Desktop e os utilitários necessários, seguindo a instalação do Meu MCP. Use somente ferramentas e dependências revisadas. A instalação principal e sua fila permanecem separadas. A disponibilidade de Homebrew e Docker Desktop para essa conta depende da configuração local. Uma preparação administrativa inicial pode ser necessária.
3. Configure uma conexão MCP exclusiva para essa instalação, seguindo o guia do túnel privado. Não compartilhe a conexão, nem conceda acesso à conta principal.
4. No terminal da conta dedicada, dentro da instalação revisada da versão 0.5.0, ative e verifique:

```sh
.venv/bin/python ctl.py init-native-development --confirm-private-plugin --confirm-dedicated-account
.venv/bin/python ctl.py workspaces
.venv/bin/python ctl.py verify-native-development
```

A ativação cria o workspace `native-development`, em `~/Meu-MCP-Native-Work`, e um perfil local privado. O comando de verificação deve retornar `passed: true`. O perfil não pode ser ativado pelo MCP. O diretório geral do Docker e os comandos nativos antigos conservam suas autorizações.

## Uso

Verifique `development_commands_enabled: true` no workspace `native-development`. Utilize a ferramenta `submit_development_command` com executável absoluto, argv separado, cwd relativo e timeout de até 3600 segundos. Exemplo:

```json
{"argv":["/bin/echo","MEU_MCP_NATIVE_OK"],"cwd":"","timeout":30}
```

O job entra na fila sem aprovação por chamada. Confirme o estado terminal e os logs. O perfil mantém um HOME de desenvolvimento e um prefixo local persistente para instalações sem sudo. Use ambientes virtuais, dependências por projeto e binários já disponíveis na conta. Não presuma que o Docker Desktop, socket ou Homebrew da conta principal estejam acessíveis. Se necessário, configure o Docker da própria conta e seus compartilhamentos localmente, sem reutilizar credenciais ou permissões da conta pessoal. Os comandos nativos não herdam variáveis de credenciais do serviço.

## Revogação

No terminal local:

```sh
.venv/bin/python ctl.py revoke-native-development
.venv/bin/python ctl.py workspaces
```

Jobs automáticos que ainda não começaram falham na revalidação. Para jobs em execução, cancele e verifique o encerramento de processos localmente. Em caso de suspeita de comprometimento, interrompa a conexão e o worker e inspecione a conta e o serviço. A revogação não desfaz efeitos de comandos anteriores. Jobs antigos em aprovação não são automaticamente liberados.

## Validação

Os testes unitários exercitam a fila, a persistência do HOME, a revogação, a preservação de aprovações anteriores e as condições do perfil. A identidade da conta é simulada nos testes de fila. A ativação real, a instalação de dependências e o acesso ao Docker Desktop precisam ser homologados na conta dedicada em macOS.