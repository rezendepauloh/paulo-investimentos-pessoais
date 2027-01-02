# AGENTS.md — Diretrizes para Agentes Autônomos de Programação

Este documento centraliza as diretrizes arquiteturais, padrões de engenharia de software, regras de conduta operacional e instruções para agentes autônomos de IA que colaboram no repositório **paulo-investimentos-pessoais**.

---

## 🎯 1. Visão Geral e Propósito do Projeto

O **Paulo Investimentos Pessoais** é uma plataforma e ecossistema analítico financeiro desenvolvido em **Python (FastAPI)** com **VanillaJS + PWA 100% Offline**, desenhado para gestão patrimonial, inteligência financeira, acompanhamento de carteira e controle orçamentário.

### Principais Capacidades:
- **Painel Patrimonial & Visualização (FastAPI + VanillaJS + Plotly.js Offline + PWA):** Saldo patrimonial líquido, distribuição por classe de ativos (Ações BR, FIIs, Stocks/ETFs EUA, Renda Fixa), acompanhamento de metas orçamentárias, fluxo de caixa e consulta offline via Service Worker + IndexedDB (zero CDNs).
- **Cálculo de Desempenho & Benchmarks:** Rentabilidade histórica por cotas (**TWR - Time-Weighted Rate of Return**), splits oficiais e comparativo direto contra benchmarks de mercado (**CDI, IPCA, Ibovespa e S&P 500**) a partir de APIs financeiras e cotações em tempo real (`yfinance`).
- **Análise Fundamentalista:** Balanço Patrimonial, DRE e Fluxo de Caixa histórico importados automaticamente para múltiplos anos/trimestres.
- **Consultoria por Inteligência Artificial:** Recomendações didáticas de alocação de carteira baseadas em princípios financeiros modernos via **Google Gemini**.
- **Ingestão Inteligente & Conciliação Híbrida:** Leitura multimodal de comprovantes (OCR com Gemini Vision e Pydantic), decodificação de arquivos bancários (.OFX / .CSV), Open Finance via Pluggy e editor interativo (`st.data_editor`) com detector de duplicidades por hash SHA-256.
- **Camada de Dados Híbrida (Google Sheets + SQLite Local):**
  - *Google Sheets:* Fonte da verdade histórica do usuário (`gspread` e OAuth em `credentials.json`).
  - *SQLite Local (`data/investimentos.db` / `data/financas.db`):* Cache relacional de alta performance para sincronização incremental (Delta Sync), cotações e histórico contábil.

---

## 🔄 2. Ciclo de Engenharia Obrigatório por Tarefa

Todos os agentes autônomos devem seguir o fluxo estruturado de engenharia:

```mermaid
flowchart TD
    A["1. Avaliar Requisitos & Código<br/>(Análise & Diagnóstico)"] --> B["2. Planejar a Implementação<br/>(Estrutura & Compatibilidade)"]
    B --> C["3. Implementar e Executar Testes<br/>(Testes Unitários & Integração)"]
    C --> D["4. Sincronizar Documentações<br/>(AGENTS.md, README, .env.example)"]
```

### 1️⃣ Avaliar Requisitos & Código (Análise & Diagnóstico)
- Ler atentamente os arquivos envolvidos antes de aplicar modificações.
- Avaliar impactos no esquema SQLite, contratos de dados com o Google Sheets, e interfaces do Streamlit.
- Verificar testes existentes em `tests/` antes de realizar refatorações.

### 2️⃣ Planejar a Implementação (Planejamento Estruturado)
- Estruturar em passos claros as mudanças a serem realizadas.
- Preservar integridade de regras financeiras (fórmulas TWR, conversões cambiais e cálculos contábeis).
- Garantir que comentários técnicos e docstrings pré-existentes sejam preservados.

### 3️⃣ Implementar e Executar Testes Automatizados (Validação Rigorosa)
- Novas funcionalidades, parsers ou correções de regras de cálculo devem ser acompanhadas de testes automatizados (`tests/unit/`, `tests/integration/`).
- Executar a suíte de testes com runner de integridade:
  ```bash
  python tests/run_all.py
  # Ou testes específicos:
  pytest tests/unit/
  ```
- **Critério de Aceite:** 100% de aprovação na suíte de testes (0 falhas, 0 erros).

### 4️⃣ Sincronizar Documentações (Sincronização & Persistência — *Docs as Code*)
- **Documentação Bilíngue Obrigatória (Inglês padrão + Português `.pt-BR.md`):**
  - Toda nova documentação ou alteração em arquivos `.md` (`README.md` e `Docs/**/*.md`) deve ser mantida **sincronizada nos dois idiomas**: **Inglês** como arquivo padrão (`README.md`, `Docs/.../arquivo.md`) e **Português (PT-BR)** com sufixo `.pt-BR.md` (`README.pt-BR.md`, `Docs/.../arquivo.pt-BR.md`).
  - Cada par deve conter o seletor de idioma no topo e tradução integral (sem resumos ou omissões), preservando tabelas, fórmulas TeX, blocos de código, figuras e links relativos.
  - Validar obrigatoriamente antes de concluir qualquer tarefa via `./scripts/check-docs-i18n.sh` e `tests/integration/test_docs_governance.py`.
- Refletir adições de variáveis de ambiente no `.env.example`.
- Manter o `AGENTS.md`, `README.md`, `README.pt-BR.md`, `Docs/README.md`, `Docs/README.pt-BR.md` e `Docs/testes/suite_de_testes_automatizados.md` (e `.pt-BR.md`) alinhados às novas implementações, scripts, testes e parsers de instituições financeiras.
- **Barreira Automática de Documentação (`tests/integration/test_docs_governance.py`):** a suíte de testes falha automaticamente caso exista:
  - Arquivo `.md` em inglês (`README.md` ou `Docs/**/*.md`) sem seu respectivo par `.pt-BR.md` (ou vice-versa), validado também por `scripts/check-docs-i18n.sh`.
  - Arquivo `.md` ou `.pt-BR.md` órfão em `Docs/` (não indexado no respectivo índice `Docs/README.md` / `Docs/README.pt-BR.md` e `README.md` / `README.pt-BR.md`).
  - Módulo em `src/`, script em `scripts/` ou arquivo de teste em `tests/` ausente na documentação principal.
  - Link Markdown relativo ou referência de imagem quebrada em `README.md`, `README.pt-BR.md`, `AGENTS.md` ou `Docs/**/*.md`.
  - Arquivo `.md` ou `.pt-BR.md` em `Docs/` sem título `# H1` válido.
  - Variável de ambiente lida no código sem documentação correspondente no `.env.example`.
  - Referência `<!-- doc-ref: caminho/arquivo::simbolo -->` apontando para arquivo ou símbolo inexistente (validado via AST em Python e regex em Bash/outras linguagens).
  - Flag CLI (`--flag`) do orquestrador `00-iniciar.sh` não documentada no `README.md` e `README.pt-BR.md`.

### ✅ Definition of Done (DoD)
Antes de encerrar qualquer tarefa, o agente deve obrigatoriamente garantir:
- [ ] **Versionamento SemVer (`VERSION`):** sempre incrementar `VERSION` seguindo SemVer após alterações:
  - **Patch (`0.0.X`)**: correções de bug, ajustes de texto, documentação ou refatorações internas sem novos recursos.
  - **Minor (`0.X.0`)**: nova funcionalidade compatível.
  - **Major (`X.0.0`)**: mudança incompatível (*breaking change*) ou alteração estrutural grande.
- [ ] **Permissões executáveis:** aplicar `chmod +x` em novos scripts (`.sh` ou utilitários executáveis), quando aplicável.
- [ ] **Suíte de testes verde:** executar `python3 tests/run_all.py` com **0 falhas e 0 erros** (incluindo segurança e barreira Docs as Code).
- [ ] **Sincronia de guias via `doc-ref`:** se `git diff` alterou comportamento visível, verificar `rg 'doc-ref:' Docs/` e atualizar os guias impactados.
- [ ] **Conferência de estado Git:** inspecionar `git status -sb` e `git diff --stat` para garantir ausência de arquivos temporários ou alterações indesejadas.
- [ ] **Sem commit/push automático:** **nunca executar `git commit` nem `git push` automaticamente** — sempre aguardar solicitação explícita do usuário.

---

## 🏛️ 3. Arquitetura do Sistema e Estrutura de Diretórios

```text
paulo-investimentos-pessoais/
├── 00-iniciar.cmd              # Atalho de execução rápida para Windows
├── 00-iniciar.sh               # Inicializador para Linux / WSL (Docker Compose)
├── AGENTS.md                   # Diretrizes universais para agentes autônomos (este arquivo)
├── Dockerfile                  # Container Python 3.12-slim-bookworm + uv + Uvicorn
├── docker-compose.yml          # Orquestração do app FastAPI + PWA de desenvolvimento (porta 8502)
├── docker-compose.server.yml   # Orquestração para servidor de produção / homelab
├── pyproject.toml              # Dependências e metadados do projeto (gerenciados via uv)
├── uv.lock                     # Lockfile determinístico de dependências (uv)
├── cspell.json                 # Dicionário de termos do verificador ortográfico
│
├── .github/                    # Automação CI/CD (GitHub Actions)
│   └── workflows/
│       └── deploy.yml          # Deploy automático no homelab (UmbrelOS) via self-hosted runner
│
├── data/                       # Armazenamento local de credenciais e bancos
│   ├── credentials.json        # Chave de Serviço Google Cloud (ignorado no Git)
│   ├── investimentos.db        # Banco de dados local SQLite
│   └── financas.db             # Banco de dados complementar SQLite
│
├── logs/                       # Logs rotativos particionados (3MB, máx 3 arquivos rotacionados)
│   ├── app/                    # Ciclo de vida e eventos gerais
│   ├── components/             # Eventos do header e barra lateral
│   ├── database/               # Logs de transações e delta sync do SQLite
│   ├── services/               # Logs de conectores externos e APIs
│   └── tabs/                   # Logs específicos de cada aba/módulo
│
├── src/                        # Código-fonte modular da aplicação
│   ├── api/                    # Camada HTTP FastAPI (REST/SSE) + Auth Fail-Closed
│   │   ├── main.py             # Factory create_app(), middlewares (Host/CSP) e shell PWA
│   │   ├── auth.py             # Cookies HttpOnly, Double-Submit CSRF e Fail-Closed Auth
│   │   ├── dependencies.py     # Estado de runtime compartilhado (use_mock, versão, caminhos)
│   │   └── routers/            # Endpoints modulares da API
│   │       ├── tasks.py        # Status e streaming SSE (/api/tasks/stream) de background tasks
│   │       ├── configuracoes.py # Configurações, sincronizações e diagnósticos (/api/config/*)
│   │       ├── visao_geral.py  # Patrimônio, saúde financeira, alocação e fluxo (/api/visao-geral/*)
│   │       ├── mural_financeiro.py # Mural mensal linha a linha e dossiê anual (/api/mural/*)
│   │       ├── cartao_credito.py # Projeção de parcelas e solvência (/api/cartao/*)
│   │       ├── extratos.py     # Extratos de receitas, despesas, dividendos e ordens (/api/extratos/*)
│   │       ├── desempenho.py   # Rentabilidade TWR, benchmarks BCB/Yahoo e ganho real (/api/desempenho/*)
│   │       ├── fundamentalista.py # Indicadores ADC, demonstrativos e proventos FIIs (/api/fundamentalista/*)
│   │       ├── consultoria_ia.py # Consultoria estratégica de alocação via Gemini (/api/consultoria-ia/*)
│   │       ├── importar_gastos.py # Ingestão OCR/OFX/CSV/Pluggy, reconciliação B3 e commit (/api/importar/*)
│   │       └── editor_planilhas.py # Edição bidirecional de planilhas e SQLite (/api/editor/*)
│   ├── database/               # Camada de persistência local SQLite
│   │   └── db_manager.py       # Gestão de conexões, delta sync, criação de tabelas e índices
│   ├── services/               # Regras de negócio, integrações e cálculo
│   │   ├── parsers/            # Parsers dedicados por instituição bancária (Strategy)
│   │   │   ├── base_parser.py        # Contrato abstrato BaseBankParser
│   │   │   ├── b3_parser.py          # Parser de notas/extratos B3
│   │   │   ├── c6_parser.py          # Parser de extratos e faturas C6 Bank
│   │   │   ├── generic_parser.py     # Parser genérico fallback OFX/CSV
│   │   │   ├── inter_parser.py       # Parser Banco Inter (conta e cartão)
│   │   │   ├── mercadopago_parser.py # Parser Mercado Pago
│   │   │   ├── nubank_parser.py      # Parser Nubank (conta e cartão)
│   │   │   ├── pay99_parser.py       # Parser 99Pay
│   │   │   ├── sicredi_parser.py     # Parser Sicredi
│   │   │   ├── store_cards_parser.py # Parser de cartões de loja (Renner, etc.)
│   │   │   ├── vuon_parser.py        # Parser Vuon Card
│   │   │   └── xp_parser.py          # Parser XP Investimentos
│   │   ├── data_loader.py      # Carga e sanitização Google Sheets / SQLite
│   │   ├── analytics.py        # Motor de cálculos TWR, cotações e benchmarks
│   │   ├── async_tasks.py      # Gerenciador de tarefas em segundo plano (Background Worker)
│   │   ├── cache.py            # Cache TTL e de recursos em memória thread-safe (sem dependência de UI)
│   │   ├── credit_card_projection.py # Projeção de parcelas de cartão de crédito e solvência
│   │   ├── fundamental_analysis.py   # Indicadores fundamentalistas e demonstrativos
│   │   ├── monthly_ledger.py   # Consolidação mensal de entradas, saídas e saldo acumulado
│   │   ├── portfolio_health.py # Diagnóstico de saúde patrimonial e reserva de emergência
│   │   ├── recurring_forecast.py # Projeção de receitas e despesas recorrentes
│   │   ├── ai_allocator.py     # Consultoria e otimização de carteira via Gemini
│   │   ├── deduplication.py    # Gerador de hash SHA-256 e detector inteligente de duplicidades
│   │   ├── ingestion_parser.py # Parsers de extratos OFX, CSV e OCR multimodal
│   │   └── pluggy_service.py   # Conector com Open Finance (Pluggy API)
│   ├── utils/                  # Utilitários compartilhados
│   │   ├── formatting.py       # Formatação monetária PT-BR, porcentagens e normalizações
│   │   ├── logger.py           # Logger rotativo centralizado com filtro de redação de segredos
│   │   └── security.py         # Fail-Closed Auth, PBKDF2, HMAC, whitelists e defesa DoS/XSS/XXE/Zip-Bomb
│
├── scripts/                    # Scripts utilitários de diagnóstico, manutenção e migração
│   ├── auto_ajustar_splits.py  # Script de reconciliação de desdobramentos de ações
│   ├── check-docs-i18n.sh      # Validador automático de paridade bilíngue (EN + PT-BR)
│   ├── corrigir_planilha.py    # Sanitização e correção em lote de registros
│   ├── diagnostico.py          # Validação de integridade do ambiente e banco
│   ├── download_libs.py        # Download de bibliotecas frontend e fontes 100% offline em web/vendor/
│   └── remover_linha_eztc.py   # Remoção cirúrgica de lançamento distorcido na planilha
│
├── web/                        # Frontend SPA/PWA Offline (VanillaJS + Zero CDN em web/vendor/)
│
├── tests/                      # Suíte de testes automatizados
│   ├── conftest.py             # Fixtures e mocks compartilhados do Pytest
│   ├── run_all.py              # Runner customizado unificado
│   ├── test_helpers.py         # Helpers para injeção de dados de teste
│   ├── unit/                   # Testes unitários de serviços e utilitários
│   └── integration/            # Testes de integração (fluxo SQLite, delta sync, parsers)
│
└── Docs/                       # 📚 Central Unificada de Documentação Técnica
    ├── README.md               # Índice mestre navegável com hyperlinks
    ├── arquitetura/            # Decisões de engenharia, banco híbrido, TWR e parsers
    ├── guias/                  # Manuais de deploy, credenciais, conciliação e manutenção
    ├── testes/                 # Documentação e execução da suíte de testes
    └── issues/                 # Backlog e histórico de entregas
```

---

## 🎨 4. Diretrizes de Geração de Código e Formatação

1. **Padrão Numérico Brasileiro (PT-BR):**
   - Valores exibidos em cards, tabelas e gráficos devem usar vírgula como separador decimal e ponto como separador de milhar (ex: `R$ 1.250,50`).
2. **Moedas e Conversão Cambial Dinâmica:**
   - Exibir máscaras apropriadas de acordo com a origem (`R$ #.###,##` ou `US$ #.###,##`).
   - Nas consolidações globais da carteira, unificar o patrimônio em BRL utilizando a cotação cambial em tempo real.
3. **Diretrizes de Segurança (SecOps & Fail-Closed):**
   - Nunca armazene segredos, tokens, IPs privados de infraestrutura ou senhas em arquivos versionados; mantenha `.env` com permissão `chmod 600` e `data/credentials.json` protegido.
   - Preserve validações via `src/utils/security.py` (whitelists de identificadores SQL, tickers e Spreadsheet IDs, `sanitize_html`, `sanitize_spreadsheet_cell`, limites anti-Zip-Bomb/DoS e redação de logs).
   - Serviços e WebUI devem operar em **Fail-Closed**: não iniciar ou autenticar caso `REQUIRE_AUTH=true` esteja sem `DASHBOARD_AUTH_PASSWORD_HASH` / `DASHBOARD_SESSION_SECRET`.
4. **Respostas Diretas e Eficientes:**
   - Otimize para concisão e alta densidade técnica.
   - Forneça dados estruturados e código limpo, sem prolixidade.

