# Configuração do túnel privado

O cliente OpenAI Secure MCP Tunnel conecta o servidor MCP local ao plano de controle hospedado pela OpenAI, sem exigir um servidor HTTP público. Consulte os guias oficiais de [instalação](https://github.com/openai/tunnel-client/blob/master/docs/onboarding.md), [permissões](https://github.com/openai/tunnel-client/blob/master/docs/permissions.md) e [configuração](https://github.com/openai/tunnel-client/blob/master/docs/configuration.md). A disponibilidade do produto, as telas e as opções da CLI podem mudar.

## 1. Criar um túnel

Acesse [Tunnels na plataforma OpenAI](https://platform.openai.com/settings/organization/tunnels) e crie um túnel para seu ambiente pessoal. Guarde o identificador localmente. Crie uma chave de runtime restrita às permissões Tunnels Read e Use, seguindo o guia oficial. Não utilize chave administrativa no serviço.

Confira se sua conta ou workspace do ChatGPT permite MCP personalizado. Restrinja a invocação ao único operador autorizado. O servidor stdio não implementa identidade individual nem autorização por usuário. Não compartilhe um MCP com controle da máquina em toda uma organização.

## 2. Instalar o cliente

```sh
brew install openai/tools/tunnel-client
tunnel-client --version
tunnel-client help quickstart
```

Substitua o marcador SEU_ID_DO_TUNEL pelo identificador do seu túnel:

```sh
tunnel-client init --sample sample_mcp_stdio_local \
  --profile mcp-local \
  --tunnel-id SEU_ID_DO_TUNEL \
  --mcp-command "$HOME/mcp-local/mcp-stdio"
```

Siga a documentação oficial para configurar `control_plane.api_key` com uma referência `file:` a um arquivo privado da chave de runtime. Use caminhos absolutos, diretório privado e permissões `0600` no arquivo. Nunca cole a chave em conversas, coloque-a no repositório, passe-a como argumento de linha de comando ou a armazene no workspace geral. Não sobrescreva perfis de outros serviços.

```sh
tunnel-client doctor --profile mcp-local --explain
tunnel-client run --profile mcp-local
```

Em outro terminal, consulte o endpoint local de prontidão, se estiver configurado no endereço padrão:

```sh
curl -i http://127.0.0.1:8080/readyz
```

## 3. Conectar o ChatGPT

Nas configurações de MCP ou aplicativos personalizados do ChatGPT, selecione o túnel criado e conecte-o. Use o nome Meu MCP. O servidor stdio atrás do túnel privado não fornece um servidor OAuth próprio. Caso sua configuração exija autenticação individual adicional ou não permita restringir o acesso ao operador, não habilite arquivos reais nem execução nativa.

Atualize o catálogo de ferramentas e consulte `system_status`. Confirme a versão esperada e a disponibilidade do worker e do Docker antes de executar tarefas.

## 4. Inicialização automática

Depois de validar o funcionamento em primeiro plano, siga as instruções oficiais do serviço Homebrew. Encerre o runtime em primeiro plano com Ctrl+C. Confirme o caminho do perfil e use caminhos absolutos na configuração. Se outro túnel utilizar o mesmo perfil de serviço, não o substitua.

```sh
service_profile="$(brew --prefix)/etc/tunnel-client.yaml"
if [ -e "$service_profile" ]; then
  cp -p "$service_profile" "$service_profile.backup.$(date +%Y%m%d%H%M%S)"
fi
install -m 600 "$HOME/.config/tunnel-client/mcp-local.yaml" "$service_profile"
tunnel-client doctor --profile-file "$service_profile"
brew services start openai/tools/tunnel-client
brew services info openai/tools/tunnel-client
```

Utilize o caminho real informado pelo cliente, caso seja diferente. Mantenha somente um runtime ativo para o mesmo túnel. Confirme a prontidão e uma consulta remota de status. O serviço Homebrew funciona durante a sessão de login, não antes do login ou durante a suspensão do Mac. Configure o Docker Desktop para iniciar com a sessão, se desejar.

Para interromper ou revogar o acesso, desconecte o aplicativo, interrompa o serviço e revogue o túnel ou a chave conforme necessário. Conclua ou cancele os jobs ativos antes de parar o worker.

```sh
brew services stop openai/tools/tunnel-client
cd ~/mcp-local
.venv/bin/python ctl.py agent stop worker
```
