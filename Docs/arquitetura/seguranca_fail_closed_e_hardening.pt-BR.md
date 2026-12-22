🌐 **Idioma / Language:** [English](seguranca_fail_closed_e_hardening.md) | **Português (PT-BR)**

# 🔒 Arquitetura de Segurança (Fail-Closed & Hardening)

<!-- doc-ref: src/utils/security.py::hash_password_pbkdf2 -->
<!-- doc-ref: src/utils/security.py::redact_secrets -->
<!-- doc-ref: src/utils/logger.py::SecretRedactingFilter -->

> **Objetivo:** Documentar as camadas de defesa, autenticação, sanitização e auditoria automatizada implementadas em `src/utils/security.py` e na camada FastAPI (`src/api/main.py` e `src/api/auth.py`).

---

## 1. Princípio Fail-Closed

A aplicação adota postura **Fail-Closed** por padrão: quando `REQUIRE_AUTH=true`, o painel **bloqueia a inicialização** (`st.stop()`) caso as credenciais obrigatórias não estejam configuradas corretamente no ambiente.

### Variáveis Críticas (`.env` com `chmod 600`)
- `REQUIRE_AUTH`: Ativa a barreira de autenticação (`true` recomendado em produção).
- `DASHBOARD_AUTH_PASSWORD_HASH`: Hash PBKDF2 da senha de acesso (gerado via `hash_password_pbkdf2`).
- `DASHBOARD_SESSION_SECRET`: Segredo HMAC com no mínimo 16 caracteres (recomendado >= 32).
- `ALLOWED_HOSTS`: Whitelist de Host Headers permitidos (padrão: `localhost,127.0.0.1`).
- `BIND_ADDRESS`: Interface de bind do container Docker (padrão restrito a `127.0.0.1`).

---

## 2. Gate de Segurança no FastAPI (`src/api/main.py` & `src/api/auth.py`)

Antes de retornar qualquer dado financeiro, a camada FastAPI executa a cadeia de validação:

```mermaid
flowchart TD
    A["Requisição WebUI"] --> B{"Host Header na\nALLOWED_HOSTS?"}
    B -- Não --> B1["403 Forbidden (st.stop)"]
    B -- Sim --> C{"validate_runtime_security_config()\nOK?"}
    C -- Não --> C1["Bloqueio Fail-Closed (st.stop)"]
    C -- Sim --> D{"REQUIRE_AUTH=true?"}
    D -- Não --> G["Libera Painel"]
    D -- Sim --> E{"Token HMAC válido\n(session_state / cookie)?"}
    E -- Sim --> G
    E -- Não --> F["Formulário de Login\n(AuthService + Rate Limit)"]
```

- **Sessão Assinada:** Tokens HMAC com expiração persistidos em `st.session_state` e sincronizados no cookie `paulo_inv_session` (`SameSite=Lax`).
- **Rate Limiting:** Proteção contra força bruta com respostas semânticas `401` (credencial inválida) e `429` (excesso de tentativas).

---

## 3. Controles de Sanitização e Defesa em Profundidade

Implementados em `src/utils/security.py` e `src/utils/logger.py`:

| Camada | Controle Implementado |
| :--- | :--- |
| **SQL Injection** | Whitelists estritas de identificadores SQL (tabelas e colunas) antes de qualquer consulta dinâmica |
| **Tickers & Sheets** | Validação de formatos permitidos para tickers de ativos e Spreadsheet IDs do Google Sheets |
| **XSS / HTML** | `sanitize_html` para neutralização de marcações inseguras antes da renderização |
| **Formula Injection** | `sanitize_spreadsheet_cell` para neutralizar células iniciadas com `=`, `+`, `-`, `@` antes de exportar/gravar em planilhas |
| **XXE / Zip-Bomb / DoS** | Limites de tamanho e proteção de parsing XML/OFX e arquivos compactados |
| **Vazamento em Logs** | Filtro `redact_secrets` acoplado ao logger rotativo centralizado para mascarar tokens, senhas e chaves de API |
| **Container Hardening** | Usuário não-root (`appuser`), `no-new-privileges:true`, `cap_drop: [ALL]` e volumes de código montados em modo `:ro` |

---

## 4. Auditoria Automatizada

A conformidade de segurança é verificada continuamente pela suíte de testes:
- **`tests/unit/test_security.py`**: Valida PBKDF2, HMAC, rate limiting (`401`/`429`), whitelists, anti-XSS, anti-Formula Injection, anti-XXE, anti-Zip-Bomb e redação de segredos.
- **`tests/integration/test_security_audit.py`**: Executa varredura de segredos em arquivos rastreados (`git ls-files`), valida comportamento Fail-Closed dos scripts operacionais e checa permissões de segurança.
