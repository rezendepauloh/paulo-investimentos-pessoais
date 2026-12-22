#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de Download de Bibliotecas Estáticas e Fontes Offline (Zero CDN) para PWA.

Baixa todas as dependências frontend diretamente para `web/vendor/` (ignorado no Git)
usando apenas a biblioteca padrão do Python, com verificação estrita de TLS e limite
de tamanho contra downloads excessivos.

Uso:
  python3 scripts/download_libs.py           # Baixa libs ausentes
  python3 scripts/download_libs.py --force   # Rebaixa todas as libs
  python3 scripts/download_libs.py --check   # Apenas verifica integridade local
"""
from __future__ import annotations

import argparse
import os
import re
import ssl
import sys
import urllib.request
from pathlib import Path

if sys.platform == "win32":
    os.system("")

RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
WHITE = "\033[37m"

ROOT_DIR = Path(__file__).resolve().parent.parent
VENDOR_DIR = ROOT_DIR / "web" / "vendor"
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25 MB por arquivo

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

LIBS = [
    {
        "label": "Plotly.js v2.35.2 (Gráficos interativos)",
        "url": "https://cdn.plot.ly/plotly-2.35.2.min.js",
        "dest": "plotly/plotly.min.js",
    },
    {
        "label": "Plotly.js Locale pt-BR",
        "url": "https://cdn.plot.ly/plotly-locale-pt-br-2.35.2.js",
        "dest": "plotly/plotly-locale-pt-br.js",
    },
    {
        "label": "Tabulator v6.3.1 JS (Tabelas editáveis)",
        "url": "https://cdn.jsdelivr.net/npm/tabulator-tables@6.3.1/dist/js/tabulator.min.js",
        "dest": "tabulator/tabulator.min.js",
    },
    {
        "label": "Tabulator v6.3.1 CSS (Tema Midnight Dark)",
        "url": "https://cdn.jsdelivr.net/npm/tabulator-tables@6.3.1/dist/css/tabulator_midnight.min.css",
        "dest": "tabulator/tabulator_midnight.min.css",
    },
    {
        "label": "Marked.js v15.0.7 (Renderização Markdown IA)",
        "url": "https://cdn.jsdelivr.net/npm/marked@15.0.7/marked.min.js",
        "dest": "marked/marked.min.js",
    },
    {
        "label": "DOMPurify v3.2.4 (Sanitização XSS fallback)",
        "url": "https://cdn.jsdelivr.net/npm/dompurify@3.2.4/dist/purify.min.js",
        "dest": "dompurify/purify.min.js",
    },
]

GOOGLE_FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Outfit:wght@300;400;500;600;700;800"
    "&family=JetBrains+Mono:wght@400;500;600"
    "&display=swap"
)


def _download_bytes(url: str) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"URL insegura rejeitada (HTTPS obrigatório): {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx, timeout=45) as resp:
        data = resp.read(MAX_DOWNLOAD_BYTES + 1)
        if len(data) > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Arquivo excedeu o limite seguro de {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB.")
        if not data:
            raise ValueError("Resposta vazia recebida do servidor remoto.")
        return data


def download_file(url: str, dest_path: Path, force: bool = False) -> bool:
    if dest_path.exists() and dest_path.stat().st_size > 0 and not force:
        size_kb = dest_path.stat().st_size / 1024
        print(f"     {YELLOW}⏭  {dest_path.relative_to(ROOT_DIR)} já existe ({size_kb:.1f} KB){RESET}")
        return True

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        content = _download_bytes(url)
        dest_path.write_bytes(content)
        size_kb = len(content) / 1024
        print(f"     {GREEN}✅ {dest_path.relative_to(ROOT_DIR)} ({size_kb:.1f} KB){RESET}")
        return True
    except Exception as exc:
        print(f"     {RED}❌ ERRO ao baixar {url}: {exc}{RESET}")
        return False


def download_google_fonts(force: bool = False) -> bool:
    fonts_dir = VENDOR_DIR / "fonts"
    css_dest = fonts_dir / "fonts.css"

    if css_dest.exists() and css_dest.stat().st_size > 0 and list(fonts_dir.glob("*.woff2")) and not force:
        print(f"     {YELLOW}⏭  web/vendor/fonts/fonts.css já existe (fontes locais OK){RESET}")
        return True

    print(f"{WHITE}[*] {BOLD}Baixando fontes locais WOFF2 (Outfit + JetBrains Mono | latin/latin-ext)...{RESET}")
    fonts_dir.mkdir(parents=True, exist_ok=True)

    try:
        css_raw = _download_bytes(GOOGLE_FONTS_URL).decode("utf-8")
    except Exception as exc:
        print(f"     {RED}❌ Erro ao baixar CSS do Google Fonts: {exc}{RESET}")
        return False

    blocks = re.findall(r"(/\*\s*[\w-]+\s*\*/\s*@font-face\s*\{[^}]+\})", css_raw)
    if not blocks:
        blocks = re.findall(r"(@font-face\s*\{[^}]+\})", css_raw)

    filtered_blocks = [
        block
        for block in blocks
        if not any(tag in block for tag in ("/* cyrillic", "/* vietnamese", "/* greek", "/* arabic"))
    ]
    optimized_css = "\n".join(filtered_blocks)
    font_urls = sorted(set(re.findall(r"url\((https://fonts\.gstatic\.com/[^)]+)\)", optimized_css)))

    if not font_urls:
        print(f"     {RED}❌ Nenhuma URL de fonte WOFF2 encontrada no CSS retornado.{RESET}")
        return False

    print(f"  {CYAN}⬇ Baixando {len(font_urls)} arquivos .woff2 essenciais...{RESET}")
    all_ok = True
    for font_url in font_urls:
        font_filename = font_url.rsplit("/", 1)[-1]
        if not re.match(r"^[A-Za-z0-9._-]+\.woff2$", font_filename):
            print(f"     {RED}❌ Nome de arquivo de fonte inválido rejeitado: {font_filename}{RESET}")
            all_ok = False
            continue
        ok = download_file(font_url, fonts_dir / font_filename, force=force)
        if not ok:
            all_ok = False
        optimized_css = optimized_css.replace(font_url, f"./{font_filename}")

    css_dest.write_text(
        "/* Fontes locais WOFF2 (Outfit + JetBrains Mono) — geradas por scripts/download_libs.py */\n\n"
        + optimized_css
        + "\n",
        encoding="utf-8",
    )
    print(f"     {GREEN}✅ web/vendor/fonts/fonts.css gerado com sucesso!{RESET}")
    return all_ok


def check_vendor_assets() -> bool:
    missing = []
    for item in LIBS:
        path = VENDOR_DIR / item["dest"]
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(str(path.relative_to(ROOT_DIR)))

    fonts_css = VENDOR_DIR / "fonts" / "fonts.css"
    if not fonts_css.is_file() or fonts_css.stat().st_size == 0:
        missing.append(str(fonts_css.relative_to(ROOT_DIR)))

    if missing:
        print(f"{RED}❌ Bibliotecas offline ausentes em web/vendor/:{RESET}")
        for m in missing:
            print(f"   - {m}")
        return False

    print(f"{GREEN}✅ Todas as bibliotecas offline e fontes locais estão presentes em web/vendor/.{RESET}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Baixa bibliotecas frontend offline em web/vendor/.")
    parser.add_argument("--force", action="store_true", help="Força o re-download de todas as bibliotecas.")
    parser.add_argument("--check", action="store_true", help="Verifica apenas se todos os arquivos existem.")
    args = parser.parse_args()

    if args.check:
        return 0 if check_vendor_assets() else 1

    print(f"{CYAN}{BOLD}📦 Preparando bibliotecas frontend 100% offline em web/vendor/...{RESET}")
    VENDOR_DIR.mkdir(parents=True, exist_ok=True)

    all_ok = True
    for item in LIBS:
        print(f"{WHITE}[*] {BOLD}{item['label']}{RESET}")
        if not download_file(item["url"], VENDOR_DIR / item["dest"], force=args.force):
            all_ok = False

    if not download_google_fonts(force=args.force):
        all_ok = False

    if all_ok:
        print(f"\n{GREEN}{BOLD}🎉 Todas as bibliotecas offline estão prontas em web/vendor/!{RESET}")
        return 0
    print(f"\n{RED}{BOLD}⚠️ Algumas bibliotecas falharam no download. Verifique sua conexão e tente novamente.{RESET}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
