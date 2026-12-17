# Warehouse Upload Orders Automation

**Python · Selenium · Excel · XML · SQLite**

Demonstração independente de um processo genérico de importação de ordens, da planilha até um gateway web fictício. O fluxo reduz digitação repetitiva, facilita validação e permite rastrear lotes importados.

## Funcionalidades

- Importação de CSV ou XLSX com ordem, item e quantidade.
- Validação de formato, duplicidade e quantidade antes de gerar o arquivo.
- Geração de XML determinístico, agrupado por ordem.
- Upload automatizado pelo Selenium em um gateway local.
- Validação de XML no gateway e deduplicação de lotes por hash do conteúdo normalizado.
- Auditoria SQLite e relatório de execução JSON.

## Arquitetura

```mermaid
flowchart LR
  A[CSV ou XLSX] --> B[Validação Python]
  B --> C[XML fictício]
  C --> D[Selenium]
  D --> E[Gateway web local]
  E --> F[(SQLite)]
  B --> G[Relatório JSON]
  E --> G
```

## Execução

Requisitos: Python 3.10+, Chrome ou Chromium compatível e dependências. O Selenium Manager poderá obter o driver.

```bash
python -m pip install -r requirements.txt
python gateway.py
```

O gateway está em `http://127.0.0.1:8766`. Em outro terminal, execute:

```bash
python automate.py --upload --visible
```

Para apenas validar a planilha e gerar o XML, execute `python automate.py`. Use `--input caminho.xlsx` para ler Excel; a primeira planilha precisa conter as colunas `order_id`, `item_code` e `quantity`.

Os dados de exemplo estão em `examples/orders.csv`. Os arquivos de saída ficam em `runtime/` (fora do controle de versão). Reenviar o mesmo lote retorna `DUPLICATE` sem adicionar outra entrada à auditoria.

## Testes

```bash
python -m unittest discover -s tests -v
```

Defina `RUN_BROWSER_TESTS=1` no ambiente antes da execução para ativar o teste Selenium em navegador real.

## Privacidade e escopo

Projeto de estudo: todos os dados, identificadores, XML e telas são fictícios, criados de forma independente. Não foram usados sistemas, código, credenciais, padrões de integração proprietários ou indicadores internos de empresas. O gateway aceita apenas arquivos pequenos e roda exclusivamente em loopback; não é um serviço de produção.

**Autor do portfólio:** Diogo Ferreira Rezende. A versão demonstrativa foi elaborada com assistência de IA e deve ser revisada e compreendida como projeto de estudo.
