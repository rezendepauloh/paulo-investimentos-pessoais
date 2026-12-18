#!/usr/bin/env bash
# ==============================================================================
# check-docs-i18n.sh — Bilingual Documentation Parity Validator (EN + PT-BR)
#
# Verifies that README.md and every Markdown file under Docs/ (recursively)
# has its corresponding .pt-BR.md pair (and vice-versa).
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOCS_DIR="${REPO_ROOT}/Docs"

errors=0

check_pair() {
    local file="$1"
    local rel="${file#${REPO_ROOT}/}"

    if [[ "${file}" == *.pt-BR.md ]]; then
        local en_file="${file%.pt-BR.md}.md"
        if [[ ! -f "${en_file}" ]]; then
            echo "❌ Missing English counterpart for: ${rel} (expected: ${en_file#${REPO_ROOT}/})" >&2
            errors=$((errors + 1))
        fi
    else
        local pt_file="${file%.md}.pt-BR.md"
        if [[ ! -f "${pt_file}" ]]; then
            echo "❌ Missing Portuguese counterpart for: ${rel} (expected: ${pt_file#${REPO_ROOT}/})" >&2
            errors=$((errors + 1))
        fi
    fi
}

# 1. Check root README pair
if [[ -f "${REPO_ROOT}/README.md" ]]; then
    check_pair "${REPO_ROOT}/README.md"
else
    echo "❌ Missing root README.md" >&2
    errors=$((errors + 1))
fi

if [[ -f "${REPO_ROOT}/README.pt-BR.md" ]]; then
    check_pair "${REPO_ROOT}/README.pt-BR.md"
else
    echo "❌ Missing root README.pt-BR.md" >&2
    errors=$((errors + 1))
fi

# 2. Check all Markdown files under Docs/
if [[ ! -d "${DOCS_DIR}" ]]; then
    echo "❌ Docs/ directory not found at ${DOCS_DIR}" >&2
    exit 1
fi

while IFS= read -r -d '' md_file; do
    check_pair "${md_file}"
done < <(find "${DOCS_DIR}" -type f -name "*.md" -print0 | sort -z)

if [[ "${errors}" -gt 0 ]]; then
    echo "" >&2
    echo "💥 Bilingual documentation check failed with ${errors} missing counterpart(s)." >&2
    exit 1
fi

echo "✅ Bilingual documentation parity OK (all README and Docs/ pairs verified)."
