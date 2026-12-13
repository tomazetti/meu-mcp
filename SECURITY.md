# Política de segurança

## Modelo de confiança

O Meu MCP 0.8.x é software experimental para um único operador confiável e não passou por auditoria independente. O servidor confia integralmente nos clientes capazes de chegar à conexão MCP. A execução nativa é automática e irrestrita na conta macOS do worker, sem aprovação por job.

O executor Docker utiliza IDs imutáveis de imagens locais, rede desabilitada por padrão, sistema de arquivos raiz somente leitura, capacidades reduzidas, no-new-privileges, usuário não root e limites de CPU, memória e processos. O template geral monta exclusivamente um diretório dedicado com escrita. São medidas de contenção, não garantia contra vulnerabilidades do Docker, kernel ou imagens. Atualize o host e as dependências, e não inclua credenciais nas imagens.

O perfil `general/development-online` exige autorização local adicional. O job fica em uma rede interna com gateway isolado, sem rota externa direta, e usa um proxy efêmero sem montagens, que valida nomes exatos autorizados ou, após opção local explícita na versão 0.7.0, aceita todos os nomes DNS públicos válidos sem lista individual. Em ambos os modos resolve somente endereços IPv4 públicos na porta 443. A opção pública amplia a superfície de transferência de dados para a internet; não a habilite sem confirmar que o workspace compartilhado não contém segredos ou dados sensíveis. Nenhum perfil anterior ganha essa autorização automaticamente. Requer Docker Engine 28+. O túnel CONNECT transporta bytes sem inspecionar o conteúdo TLS: a política selecionada restringe destinos de conexão, não garante confidencialidade, não restringe operações no serviço e não impede transferência de dados a destinos permitidos ou serviços que compartilhem o mesmo endpoint. Aplique as políticas de dados e revise dependências. O mesmo workspace fica acessível aos jobs offline e online; não coloque nele segredos ou dados sensíveis. A contenção depende da implementação do Docker e do host. Nenhum socket, credencial ou diretório adicional do host é montado.

Todo job geral pode alterar os arquivos do diretório geral. Os comandos nativos executam com as permissões reais da conta do operador, HOME real e rede do Mac. Podem usar credenciais de CLIs, arquivos, Keychain, Docker e serviços acessíveis à conta. Não há sandbox ou confirmação local. Restrinja a conexão MCP exclusivamente ao operador e trate seu comprometimento como comprometimento da conta macOS. O cancelamento encerra o grupo de processos principal, mas processos que se desacoplem podem sobreviver; inspecione localmente em caso de comportamento inesperado.

Nomes, conteúdo de arquivos e logs podem conter instruções maliciosas ou dados sensíveis. Trate-os como dados, não como autorizações. A fila e os logs ficam no host, mas resultados selecionados são enviados ao cliente conectado. Execução local não implica processamento de dados exclusivamente local. Os limites de retenção não constituem uma trilha forense imutável.

## Comunicação de vulnerabilidades

Utilize a comunicação privada de vulnerabilidades do GitHub se estiver habilitada. Caso contrário, contate o mantenedor privadamente por um canal disponível no perfil do GitHub. Não publique detalhes exploráveis, tokens, dados pessoais ou caminhos de acesso em issues públicas. Informe a versão afetada, impacto, reprodução com dados sintéticos inofensivos e possível mitigação. Não há prazo garantido de resposta ou correção.

## Resposta a incidentes

Desconecte o aplicativo MCP, interrompa o túnel, conclua ou cancele os jobs quando for seguro e pare o worker. Revogue ou substitua chaves possivelmente comprometidas. Inspecione localmente o host e os backups antes de reconectar. Consulte [túnel privado](docs/tunnel.md) e [operação](docs/development.md).
