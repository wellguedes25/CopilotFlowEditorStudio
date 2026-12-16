# Copilot MVPEP Studio V23: atualização do painel de propriedades

Este pacote **atualiza a instalação V22 existente**, sem exigir upload do ZIP no chat.

## Instalar
1. Localize a pasta V22 que você já extraiu e utiliza no computador.
2. Copie `atualizar_v23.py` e `ATUALIZAR_V23.bat` para essa pasta, ao lado de `index.html` e `new_metadata.py`.
3. Feche o servidor V22 e execute `ATUALIZAR_V23.bat`.
4. Se aparecer `V23 aplicada`, execute `INICIAR.bat` e atualize a página no navegador.

## Mudanças
- Propriedades booleanas do catálogo MV agora usam caixas de seleção, incluindo `editavel`, `obrigatorio`, `reprocessar`, `reprocessar_fechado`, `expor_para_api` e `cascata_de_regra`.
- Marcado é salvo como string `true`; desmarcado como `false`, sem exigir digitação.
- `texto_padrao` e `valor_inicial` continuam sendo texto multilinha; `tamanho` é numérico.
- Valores booleanos antigos do projeto continuam compatíveis.
- Preserva o editor visual, os cinco layouts, as posições e o gerador EDT da V22.
- Faz backup dos dois arquivos alterados antes de aplicar.

## Limitações
- É um **atualizador V23**, não um instalador independente: necessita dos arquivos locais da V22.
- Só altera propriedades encontradas no catálogo exportado da MV. Não inventa propriedades novas.
- Reutilização de metadados deve preservar suas configurações existentes no repositório; teste novos metadados em homologação.
- A interação completa no navegador e a importação MV ainda exigem validação no ambiente do usuário.
