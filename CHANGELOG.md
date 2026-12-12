# Histórico de versões

## 0.6.0

- Perfil Docker online opcional com proxy CONNECT para destinos públicos localmente aprovados, rede interna isolada e sem novos acessos ao host.
- Mesmo workspace persistente e imagem do perfil offline. Ativação e revogação exclusivamente locais, sem novas aprovações por job após ativação.
- Testes da política de saída, configuração, revogação, limpeza e integração Docker. Skill e documentação atualizadas.

## 0.5.0

- Nome público e skill padronizados como Meu MCP. Identificadores técnicos legados preservados para compatibilidade.
- Novo perfil nativo automático, exclusivo de conta macOS padrão dedicada e ativado localmente. Aprovações anteriores preservadas.
- Diretório de trabalho e ambiente de dependências persistentes no perfil nativo, sem herdar variáveis de credenciais.
- CLI local de ativação, verificação e revogação, novo contrato MCP e testes de autorização.

## 0.4.0 — 12/12/2026

Primeira versão pública do Meu MCP, anteriormente denominado MCP Local.

- Ambiente geral `general/development` com `/workspace` persistente e habilitação local única.
- Comandos Docker personalizados automáticos, operações de arquivos autorizados e fila persistente em SQLite.
- Rotina de atualização e recuperação do worker aprimorada, com 61 testes unitários.
- Aprovação nativa avulsa preservada. Jobs Docker offline não aceitam montagens arbitrárias.
- Instalação em macOS Apple Silicon, execução remota automática e persistência entre dois jobs validadas.
- Documentação em português do Brasil, política de segurança, guia de contribuição e skill opcional para o ChatGPT.

## 0.3.0

Comandos Docker personalizados automáticos em templates efêmeros explicitamente habilitados (14 ferramentas MCP).

## 0.2.0

Operações de arquivos com escopo definido, jobs nativos com aprovação local e integração ao túnel privado (13 ferramentas MCP).
