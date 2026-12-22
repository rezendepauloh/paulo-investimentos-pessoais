🌐 **Idioma / Language:** [English](suite_de_testes_automatizados.md) | **Português (PT-BR)**

# Suíte de Testes Automatizados e Integridade

> **Objetivo:** Instruções e boas práticas para execução da suíte de testes do Paulo Investimentos Pessoais.

---

## 1. Visão Geral da Suíte

A suíte de testes cobre regras de negócio financeiras, cálculos de rentabilidade, deduplicação por hash, conexões com SQLite e parsers bancários dedicados:

- **Infraestrutura e Runners (`tests/`):**
  - `run_all.py`: Runner unificado com `ColoredTestRunner` para descoberta e execução das suítes unitária e de integração.
  - `conftest.py`: Fixtures e mocks compartilhados do Pytest.
  - `test_helpers.py`: Helpers de inicialização de ambiente e injeção de dados de teste.
- **Testes Unitários (`tests/unit/`):**
  - `test_formatting.py`: Formatação de moedas (BRL/USD), números e mascaramento de privacidade.
  - `test_logger.py`: Logger rotativo, redação automática de segredos (`SecretRedactingFilter`), proteção Unicode (`SafeStreamWrapper`) e `APP_LOG_DIR`.
  - `test_deduplication.py`: Geração de assinaturas SHA-256 e detecção de duplicatas.
  - `test_analytics.py`: Fórmulas TWR, preço médio e cálculo de rentabilidade (com mocks offline de cotações).
  - `test_bank_parsers.py`: Parsers de bancos (Inter, Sicredi, C6, Nubank, 99Pay, Vuon, etc.).
  - `test_ingestion_parser.py`: Dispatcher de ingestão de extratos OFX/CSV e normalização de lançamentos.
  - `test_credit_card_projection.py`: Extração de parcelas `X/Y`, projeção futura de faturas e indicadores de solvência.
  - `test_monthly_ledger.py`: Consolidação do Mural Financeiro mensal, saldo linha a linha e comparativo mensal.
  - `test_db_manager.py`: Criação de esquemas, índices e consultas no SQLite.
  - `test_portfolio_health.py`: Diagnóstico de saúde da carteira.
  - `test_fundamental_analysis.py`: Validação de indicadores fundamentalistas.
  - `test_async_tasks.py`: Ciclo de vida de tarefas assíncronas em background, guarda contra duplicidade e captura de erros.
  - `test_cache.py`: Cache TTL e de recursos thread-safe, hashing de DataFrames, isolamento por cópia e guardrail de desacoplamento do Streamlit em `src/services/`.
  - `test_data_loader.py`: Sanitização monetária (`clean_currency`), detecção de Tabela Nativa e proteção anti-Formula Injection.
  - `test_ai_allocator.py`: Inicialização do Gemini e geração de recomendações de alocação com mocks.
  - `test_pluggy_service.py`: Autenticação Fail-Closed, cache de JWT e normalização de transações Open Finance com mocks.
  - `test_security.py`: Autenticação Fail-Closed, PBKDF2, tokens HMAC, rate limiting (`401`/`429`), whitelists SQL/Ticker/Spreadsheet ID, anti-XSS, anti-Formula Injection, anti-XXE, anti-Zip-Bomb e redação de segredos.
  - `test_recurring_forecast.py`: Projeção de receitas e despesas recorrentes.
  - `test_versioning.py`: Validação de formato SemVer em `VERSION`, sincronia com manifestos e exigência de atualização de versão em alterações funcionais.
- **Testes de Integração (`tests/integration/`):**
  - `test_api_phase1.py`: Camada FastAPI REST/SSE, autenticação Fail-Closed (`401`/`503`), bloqueio de Host Header (`403`), proteção Double-Submit CSRF, CSP estrita self-hosted, endpoints de Configurações e shell PWA sem CDNs.
  - `test_api_phase2.py`: Endpoints FastAPI da Fase 2 (`visao_geral`, `mural_financeiro`, `cartao_credito`, `extratos`), exigência de autenticação e entrega offline das views JS.
  - `test_api_phase3.py`: Endpoints FastAPI da Fase 3 (`desempenho`, `fundamentalista`, `consultoria_ia`), re-base geométrica TWR, validação de whitelist de tickers, proteção CSRF e entrega offline das views JS.
  - `test_api_phase4.py`: Endpoints FastAPI da Fase 4 (`importar_gastos` upload multipart CSV/comprovantes, deduplicação SHA-256 e commit; `editor_planilhas` whitelist, leitura, gravação bidirecional com CSRF) e entrega offline das views JS.
  - `test_data_flow.py`: Fluxo completo de leitura, sanitização e sincronização.
  - `test_security_audit.py`: Varredura contínua de segredos em `git ls-files`, validação Fail-Closed de scripts (`00-iniciar.sh`, `remover_linha_eztc.py`), checagem de hardening de infraestrutura e permissões de arquivos (`.env` `chmod 600`).
  - `test_docs_governance.py`: Barreira automática **Docs as Code** — valida paridade bilíngue (`scripts/check-docs-i18n.sh`), indexação de `Docs/` em `Docs/README.md`, `Docs/README.pt-BR.md`, `README.md` e `README.pt-BR.md`, cobertura de módulos/scripts/testes na documentação principal, integridade de links Markdown relativos em ambos os idiomas, presença de título `# H1` em todos os `.md` e `.pt-BR.md` de `Docs/` e sincronia entre variáveis de ambiente lidas no código e `.env.example`.

---

## 2. Como Executar os Testes

Como `tests/` é excluído da imagem de produção via `.dockerignore`, execute via launcher ou montando os volumes de teste em modo somente leitura:

### Via Launcher Oficial (Recomendado):

```bash
./00-iniciar.sh --test
```

### Via Docker Compose Run ou Pytest:

```bash
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" -v "$(pwd)/scripts:/app/scripts:ro" app python tests/run_all.py

# Teste específico via pytest:
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" app pytest tests/unit/test_security.py tests/integration/test_security_audit.py -v
```

---

## 3. Critério de Aceite para Novas Funcionalidades

Conforme estabelecido no [AGENTS.md](../../AGENTS.md):
- **100% de aprovação** na suíte de testes antes de qualquer commit ou deploy (0 falhas, 0 erros).
