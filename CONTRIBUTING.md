# Como contribuir

Contribuições são bem-vindas. Para alterações relevantes, abra uma issue descrevendo o caso de uso, a mudança proposta e os efeitos sobre o modelo de segurança. Mantenha o código simples e independente de projetos específicos.

Use Python 3.12 e execute `python -m unittest discover -s tests -v` em um ambiente virtual, sem privilégios de root. Adicione testes de comportamento, falhas e aplicação de políticas. Para mudanças nos serviços macOS, faça testes locais quando possível, distinguindo simulações de testes reais. Evite dependências desnecessárias e não enfraqueça a validação de caminhos, as aprovações nativas, os limites da fila ou o isolamento Docker para fazer testes passarem.

Envie um pull request com descrição, evidências de reprodução, resultados dos testes e atualização da documentação. Não inclua configurações pessoais, bancos de dados, chaves, dados reais ou conteúdo de repositórios privados. Para vulnerabilidades, consulte [SECURITY.md](SECURITY.md).
