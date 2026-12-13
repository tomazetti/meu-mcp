<div align="center">

# Meu MCP

**Seu computador. Suas ferramentas. Seu ambiente de trabalho com IA.**

Executor pessoal auto-hospedado para conectar o ChatGPT ao seu Mac, com terminal nativo irrestrito, execução em Docker, arquivos persistentes e fila de tarefas.

![Versão](https://img.shields.io/badge/vers%C3%A3o-0.8.0-2563eb)
![Python](https://img.shields.io/badge/Python-3.12-3776ab)
![Plataforma](https://img.shields.io/badge/plataforma-macOS-black)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-16a34a)

[Instalação](#instalação) · [Arquitetura](#arquitetura) · [Ferramentas](docs/tools.md) · [Segurança](SECURITY.md)

</div>

## Por que o Meu MCP?

O ambiente de execução de um assistente de IA nem sempre dispõe das ferramentas e dos arquivos do seu computador. O Meu MCP oferece uma ponte entre um cliente MCP autorizado e um executor local.

- **Um ambiente geral:** utilize `general/development` para diferentes projetos, sem cadastramento individual.
- **Execução automática:** envie comandos personalizados para o Docker, sem aprovação por job nos templates previamente habilitados.
- **Persistência:** mantenha arquivos de trabalho entre containers, com fila SQLite, logs limitados, cancelamento e registros de auditoria.
- **Terminal remoto completo:** comandos nativos são executados automaticamente na conta macOS do worker, usando o HOME real e as CLIs autenticadas dessa conta.
- **Conectividade privada:** utilize o [OpenAI Secure MCP Tunnel](https://github.com/openai/tunnel-client), sem abrir um serviço HTTP público no computador.

Projeto independente, originalmente chamado MCP Local. Não é um produto oficial da OpenAI nem da Docker. A versão inicial é experimental, voltada a um único operador confiável, e não a serviços compartilhados entre usuários.

## Arquitetura

```mermaid
flowchart LR
    A[ChatGPT ou cliente MCP] --> T[Túnel seguro]
    T --> S[Servidor MCP local stdio]
    S --> Q[(Fila SQLite e auditoria)]
    Q --> W[Worker macOS / launchd]
    W --> D[Job isolado em Docker]
    D --> P[(Diretório de trabalho persistente)]
    W --> N[Comando nativo irrestrito]
    S --> P
```

O servidor recebe as chamadas pelo túnel, valida os parâmetros e enfileira os jobs. Um worker local executa as tarefas em sequência. Cada job Docker usa um novo container, mas o diretório `/workspace` permanece disponível entre execuções no perfil geral. Os resultados selecionados podem ser transmitidos ao cliente conectado: execução local não significa que todos os dados permanecem exclusivamente no computador.

## Instalação

### 1. Pré-requisitos

macOS (instalação e persistência homologadas inicialmente em Apple Silicon), Python 3.12, Docker Desktop, Homebrew, Git e uma conta com acesso elegível ao MCP personalizado e ao Secure MCP Tunnel do ChatGPT. Linux é utilizado nos testes unitários, não na instalação do serviço macOS. Execute com sua conta normal, sem `sudo`.

```sh
brew install python@3.12 uv git
brew install --cask docker-desktop
open -a Docker
```

### 2. Instalar o executor

Com o Docker iniciado, revise a imagem base e faça a instalação em um diretório ainda inexistente. O caminho recomendado é `~/mcp-local`, utilizado pelo script de atualização.

```sh
docker pull python:3.12-slim
git clone https://github.com/tomazetti/meu-mcp.git ~/mcp-local
cd ~/mcp-local
sh install.sh
.venv/bin/python ctl.py agent install worker
.venv/bin/python ctl.py status
.venv/bin/python smoke_mcp.py
```

A instalação prepara um ambiente virtual Python, executa os testes e cria as configurações privadas de demonstração. O status deve apresentar `worker_online: true` e `docker_ready: true`. O smoke test verifica o protocolo MCP local.

### 3. Conectar o ChatGPT

Siga o [guia de configuração do túnel privado](docs/tunnel.md). Confirme que apenas o operador autorizado consegue invocar o MCP antes de habilitar o ambiente geral ou colocar arquivos reais nele. O túnel autentica a conexão, mas o servidor não autentica individualmente cada usuário de um workspace compartilhado.

### 4. Habilitar o ambiente geral

Após verificar o acesso exclusivo ao MCP, autorize localmente uma única vez:

```sh
cd ~/mcp-local
.venv/bin/python ctl.py init-general --confirm-private-plugin
.venv/bin/python ctl.py verify-general
```

O resultado esperado é `passed: true` e o marcador `MCP_LOCAL_GENERAL_PERSISTENCE_OK`.

| Parâmetro | Valor |
| --- | --- |
| Ambiente | `general` |
| Template | `development` |
| Diretório no Mac | `~/MCP-Local-Work` |
| Diretório no Docker | `/workspace` |
| Tempo máximo | 1.800 segundos |
| Rede do container | Desabilitada |
| Aprovação individual no Docker geral | Dispensada após habilitação local |

Utilize somente cópias de trabalho autorizadas, revisadas e com backup. Não coloque chaves, tokens, dados pessoais nem a configuração privada do executor nessa pasta.

## Acesso HTTPS opcional no Docker (0.6.0 ou posterior)

Habilite localmente a saída HTTPS para destinos públicos. A partir da versão 0.7.0, a opção local `--public-https` autoriza todos os nomes DNS públicos resolvidos para IPv4 público, sem cadastro individual. O modo de lista exata continua disponível. Ambos usam a mesma imagem e o mesmo diretório `/workspace`. O template offline permanece disponível. Requer Docker Engine 28 ou superior. Consulte [acesso externo e limites](docs/development.md#acesso-https-opcional) antes de ativar. O workspace compartilhado deve conter somente dados autorizados, sem segredos.

## Execução nativa irrestrita

Não há ativação nem aprovação por job. `execute_command` executa texto via `/bin/zsh -lc`; `submit_development_command` executa um `argv` exato. Ambos usam o HOME real, a rede e as permissões da conta macOS que executa o worker. Isso permite utilizar Git, Docker e outras CLIs já autenticadas. Consulte [comportamento e limites](docs/native-development.md).

## Como utilizar

No ChatGPT, selecione o MCP e solicite, por exemplo:

> Use o Meu MCP no ambiente general/development para executar um comando Python que calcule a soma dos inteiros de 1 a 100. Consulte o estado do job e apresente os logs.

A ferramenta `submit_docker_command` aceita comandos personalizados em templates habilitados. Consulte `job_status` e `job_logs` para confirmar o resultado. Veja a [referência das ferramentas](docs/tools.md) e a [skill opcional](skills/meu-mcp/SKILL.md).

## O que pode ser executado automaticamente?

| Recurso | Política |
| --- | --- |
| Receitas Docker | Conforme configuração local |
| Comandos personalizados no Docker | Automáticos nos templates habilitados |
| Arquivos no diretório geral | Leitura e escrita no escopo autorizado |
| Receitas nativas | Conforme configuração local |
| Comandos nativos avulsos (`submit_terminal_job`) | Automáticos |
| Terminal completo (`execute_command`) | Automático via `zsh`, HOME real da conta |
| Comando exato (`submit_development_command`) | Automático, HOME real da conta |
| Rede externa | HTTPS CONNECT para endpoints públicos segundo a política local (lista ou HTTPS público) no template `general/development-online`; demais templates offline |
| Socket Docker, montagens arbitrárias e credenciais do host | Indisponíveis nos jobs Docker |

A imagem padrão oferece Python. Há um Dockerfile opcional para preparar previamente uma imagem com Git, Node.js, npm, ferramentas de compilação, PostgreSQL 17 e psql. A imagem de desenvolvimento 0.7.0 aceita DEV_UID e DEV_GID para mapear a identidade não root do operador. Jobs offline não baixam dependências nem clonam repositórios remotos. O perfil online opcional pode baixar dependências públicas para `/workspace`. Consulte o [guia de desenvolvimento](docs/development.md).

## Validação e limitações

A suíte cobre fila, execução nativa automática, HOME real, Docker, arquivos, proxy HTTPS e recuperação. A instalação original em Apple Silicon também validou o túnel, o worker e a persistência entre containers. Não houve auditoria independente de segurança.

Algumas chamadas de leitura remota de arquivos retornaram resultados vazios em testes anteriores; a troca local de arquivos foi validada, mas o comportamento do conector precisa de novo teste. A inicialização após reiniciar completamente o Mac e a imagem opcional de desenvolvimento ainda precisam de homologação adicional.

O worker é serial. A sessão do macOS precisa estar ativa, com Docker e túnel disponíveis. O diretório geral não possui isolamento entre subpastas de projetos nem quota própria de disco. Leia a [política de segurança](SECURITY.md).

## Documentação

| Guia | Conteúdo |
| --- | --- |
| [Túnel privado](docs/tunnel.md) | Configuração, acesso e inicialização automática |
| [Ferramentas](docs/tools.md) | Contratos MCP e exemplos |
| [Execução nativa](docs/native-development.md) | Terminal irrestrito, ambiente e limites |
| [Desenvolvimento e operação](docs/development.md) | Imagens, testes, diagnóstico e recuperação |
| [Atualização para 0.4.0](docs/upgrade-0.4.0.pt-BR.md) | Instalações existentes da versão 0.3.0 |
| [Segurança](SECURITY.md) | Limites de confiança e comunicação de vulnerabilidades |
| [Contribuição](CONTRIBUTING.md) | Como colaborar |
| [Histórico de versões](CHANGELOG.md) | Evolução do projeto |
| [Projetos relacionados](docs/related-projects.md) | Alternativas e diferenças de escopo |

## Licença

MIT, conforme o texto original em [LICENSE](LICENSE). As dependências de terceiros mantêm suas próprias licenças.
