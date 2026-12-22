# Histórico de versões

## 0.8.1

- Histórico de jobs finalizados não bloqueia novos envios. O limite de jobs ativos passou de 16 para 256; o operador local pode ajustá-lo ou desativá-lo com `ctl.py set-queue-limit 0`.
- O worker segue serial e consulta a fila por ordem de chegada sem carregar todos os jobs na memória. O status mostra a ocupação ativa separada do histórico.

## 0.8.0

- Removido o fluxo de aprovação local e o estado funcional `pending_approval`; todos os novos jobs entram diretamente em `queued`.
- Nova ferramenta `execute_command` para execução automática via `/bin/zsh -lc`.
- `submit_development_command` disponível sem ativação, usando HOME real, rede, permissões e CLIs autenticadas da conta macOS do worker.
- Removida a exigência da conta dedicada `meumcp`. Jobs pendentes de versões anteriores são migrados automaticamente para a fila.
- Mantidos fila serial, timeout, cancelamento, logs, auditoria operacional e isolamento dos perfis Docker.

## 0.7.0

- Imagem de desenvolvimento baseada em Debian 13 com PostgreSQL 17, psql, initdb, pg_ctl, libpq-dev, curl e unzip. UID/GID configuráveis durante o build para execução não root e compatibilidade de arquivos no Mac.
- Modo HTTPS público opcional com autorização local única, sem cadastro individual de destinos DNS públicos. Preserva listas anteriores, bloqueio de redes privadas e isolamento do host.
- Teste real de inicialização do PostgreSQL, consulta SQL, usuário não root e conexão a destino HTTPS fora da lista inicial.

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
