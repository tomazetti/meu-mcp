# Política de segurança

## Modelo de confiança

O Meu MCP 0.5.x é software experimental para um único operador confiável e não passou por auditoria independente. Utilize-o somente em computadores e dados que você esteja autorizado a administrar. O servidor confia nos clientes capazes de chegar à conexão MCP. A autenticação do transporte não substitui o controle de acesso de cada usuário. Antes de habilitar o ambiente geral, confirme que somente você pode invocar o MCP. Não disponibilize o controle da máquina para um workspace compartilhado inteiro nem para a internet pública.

O executor Docker utiliza IDs imutáveis de imagens locais, rede desabilitada, sistema de arquivos raiz somente leitura, capacidades reduzidas, no-new-privileges, usuário não root e limites de CPU, memória e processos. O template geral monta exclusivamente um diretório dedicado com escrita. São medidas de contenção, não garantia contra vulnerabilidades do Docker, kernel ou imagens. Atualize o host e as dependências, e não inclua credenciais nas imagens.

Todo job geral autorizado pode alterar os arquivos do diretório geral, inclusive arquivos não expostos diretamente pela API de arquivos. Não há isolamento entre subpastas nem quota própria de disco. Use cópias de trabalho revisadas e com backup, sem dados sensíveis. Não confie automaticamente em scripts produzidos dentro do ambiente. Os comandos nativos executam com as permissões da conta do operador, fora do sandbox Docker. Comandos nativos avulsos exigem aprovação local explícita, após revisão do executável e dos argumentos. O perfil opcional de desenvolvimento automático existe somente para a conta macOS padrão separada `meumcp`, habilitada localmente. O perfil não é um sandbox: qualquer código nativo pode acessar arquivos, serviços, estado do executor e credenciais disponíveis para essa mesma conta. Não guarde credenciais pessoais nem conceda sudo à conta dedicada. A autenticação do túnel não substitui o isolamento da conta. A proteção das demais contas depende das permissões do macOS e da configuração de serviços e volumes compartilhados. Comandos aprovados não devem escapar de seu grupo de processos ou criar serviços em segundo plano.

Nomes, conteúdo de arquivos e logs podem conter instruções maliciosas ou dados sensíveis. Trate-os como dados, não como autorizações. A fila e os logs ficam no host, mas resultados selecionados são enviados ao cliente conectado. Execução local não implica processamento de dados exclusivamente local. Os limites de retenção não constituem uma trilha forense imutável.

## Comunicação de vulnerabilidades

Utilize a comunicação privada de vulnerabilidades do GitHub se estiver habilitada. Caso contrário, contate o mantenedor privadamente por um canal disponível no perfil do GitHub. Não publique detalhes exploráveis, tokens, dados pessoais ou caminhos de acesso em issues públicas. Informe a versão afetada, impacto, reprodução com dados sintéticos inofensivos e possível mitigação. Não há prazo garantido de resposta ou correção.

## Resposta a incidentes

Desconecte o aplicativo MCP, interrompa o túnel, conclua ou cancele os jobs quando for seguro e pare o worker. Revogue ou substitua chaves possivelmente comprometidas. Inspecione localmente o host e os backups antes de reconectar. Consulte [túnel privado](docs/tunnel.md) e [operação](docs/development.md).
