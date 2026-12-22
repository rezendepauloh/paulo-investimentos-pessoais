🌐 **Idioma / Language:** [English](README.md) | **Português (PT-BR)**

# 📚 Documentação Técnica — Paulo Investimentos Pessoais

> **Central unificada de documentação de engenharia, arquitetura, manuais operacionais e guias do sistema.**  
> Plataforma e ecossistema analítico financeiro desenvolvido em **Python (FastAPI)** com **VanillaJS + PWA 100% Offline**, desenhado para gestão patrimonial, inteligência financeira, acompanhamento de carteira e controle orçamentário.

---

## 🗂️ Estrutura e Mapa de Navegação da Documentação

```text
Docs/
├── README.md                                         # Índice central unificado (Inglês)
├── README.pt-BR.md                                   # Este índice central unificado (Português)
│
├── 🏛️ arquitetura/                                   # Decisões fundamentais de engenharia e modelagem
│   ├── dossie_arquitetura_sistema.pt-BR.md           # Visão global da arquitetura, fluxo de dados e serviços
│   ├── camada_dados_hibrida_sheets_sqlite.pt-BR.md   # Modelo híbrido Google Sheets + SQLite (Delta Sync e índices)
│   ├── motor_analytics_twr_benchmarks.pt-BR.md       # Motor TWR, splits, cotações e benchmarks de mercado
│   ├── pipeline_ingestao_parsers_dedicados.pt-BR.md  # Dispatcher por banco (OFX, CSV), IA multimodal e detecção SHA-256
│   ├── contexto_e_futuro_parsers.pt-BR.md            # Contexto operacional detalhado e estratégia por banco (Strategy)
│   ├── projecao_cartao_credito_e_mural_financeiro.pt-BR.md # Controle de parcelas de cartão de crédito e Mural Financeiro mensal
│   ├── saude_patrimonial_e_processamento_assincrono.pt-BR.md # Diagnóstico de saúde da carteira e workers assíncronos
│   └── seguranca_fail_closed_e_hardening.pt-BR.md    # Autenticação Fail-Closed, PBKDF2/HMAC, whitelists e hardening
│
├── 📖 guias/                                         # Manuais práticos de operação, instalação e utilitários
│   ├── instalacao_e_deploy_docker.pt-BR.md           # Deploy via Docker Compose (WSL, Linux e Servidor Homelab)
│   ├── configuracao_google_sheets_e_credenciais.pt-BR.md # Configuração OAuth, Conta de Serviço e chaves .env
│   ├── conciliacao_gastos_e_extratos.pt-BR.md        # Uso da tela de conciliação, importação de faturas e comprovantes
│   └── scripts_manutencao_e_splits.pt-BR.md          # Scripts utilitários de diagnóstico, migração e reconciliação
│
├── 🧪 testes/                                        # Suíte de testes automatizados e integridade
│   └── suite_de_testes_automatizados.pt-BR.md        # Manual de execução dos testes com ColoredTestRunner no Docker
│
└── 🚨 issues/                                        # Registro de roadmap, pendências e melhorias
    └── backlog_e_historico_de_issues.pt-BR.md        # Histórico de entregas e roadmap da plataforma
```

---

## 🚀 Acessos Rápidos Mais Utilizados

### 1. Operação Técnica e Uso Diário
- **Como subir o sistema no Docker/WSL:** [Guia de Instalação e Deploy Docker](guias/instalacao_e_deploy_docker.pt-BR.md)
- **Como obter e configurar as credenciais do Google Sheets:** [Configuração de Credenciais & Google Sheets](guias/configuracao_google_sheets_e_credenciais.pt-BR.md)
- **Como conciliar extratos e faturas de cartão:** [Guia de Conciliação e Ingestão de Gastos](guias/conciliacao_gastos_e_extratos.pt-BR.md)
- **Como ajustar desdobramentos de ações e rodar diagnósticos:** [Scripts de Manutenção e Splits](guias/scripts_manutencao_e_splits.pt-BR.md)

### 2. Engenharia e Arquitetura de Software
- **Visão macro e decisões técnicas do sistema:** [Dossiê Global de Arquitetura](arquitetura/dossie_arquitetura_sistema.pt-BR.md)
- **Como opera a persistência híbrida (Google Sheets + SQLite):** [Camada de Dados Híbrida](arquitetura/camada_dados_hibrida_sheets_sqlite.pt-BR.md)
- **Como a rentabilidade (TWR) e benchmarks são calculados:** [Motor de Analytics & Benchmarks](arquitetura/motor_analytics_twr_benchmarks.pt-BR.md)
- **Como funcionam os parsers dedicados por banco:** [Pipeline de Ingestão e Parsers Dedicados](arquitetura/pipeline_ingestao_parsers_dedicados.pt-BR.md)
- **Visão detalhada e estratégia de ingestão por banco:** [Contexto e Futuro dos Parsers](arquitetura/contexto_e_futuro_parsers.pt-BR.md)
- **Como funcionam a projeção de cartão e o Mural Financeiro:** [Projeção de Cartão de Crédito & Mural Financeiro](arquitetura/projecao_cartao_credito_e_mural_financeiro.pt-BR.md)
- **Como funcionam a saúde patrimonial e tarefas em background:** [Saúde Patrimonial & Processamento Assíncrono](arquitetura/saude_patrimonial_e_processamento_assincrono.pt-BR.md)
- **Como opera a segurança Fail-Closed e hardening:** [Arquitetura de Segurança (Fail-Closed & Hardening)](arquitetura/seguranca_fail_closed_e_hardening.pt-BR.md)

### 3. Qualidade, Testes & Roadmap
- **Como executar a suíte de testes com validação rigorosa:** [Manual de Testes Automatizados](testes/suite_de_testes_automatizados.pt-BR.md)
- **Acompanhamento do roadmap e entregas do projeto:** [Backlog e Histórico de Issues](issues/backlog_e_historico_de_issues.pt-BR.md)
- **Diretrizes para agentes autônomos de programação:** [AGENTS.md](../AGENTS.md)
