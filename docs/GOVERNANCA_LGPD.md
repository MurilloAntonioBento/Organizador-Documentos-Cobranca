# Checklist de governança e LGPD

## Uso atual

- [ ] O uso atual do Gemini Free Tier é exclusivamente para portfólio e demonstração, com dados fictícios ou sintéticos.
- [ ] A demonstração não exige pagamento.
- [ ] Não enviar documentos reais de clientes ao Free Tier.

## Antes de qualquer piloto com dados reais

Documentos com CPF/CNPJ, notas fiscais ou valores só podem ser usados após concluir todos os itens:

- [ ] Migrar previamente para o Tier Pago da API, configurado para que os dados não sejam usados para treinamento.
- [ ] Definir e documentar a base legal aplicável e fornecer aviso de privacidade adequado, conforme a LGPD.
- [ ] Definir retenção e garantir exclusão imediata dos dados no SQLite e dos arquivos temporários.
- [ ] Usar HTTPS e restringir CORS às origens autorizadas.
