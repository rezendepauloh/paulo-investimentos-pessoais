# -*- coding: utf-8 -*-
"""
Testes unitários para o sistema de logging centralizado (src.utils.logger).
"""
import io
import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tests.test_helpers  # noqa: F401
from src.utils import logger as logger_mod


class _AsciiOnlyStream:
    """Simula um stream Windows/ASCII que lança UnicodeEncodeError para emojis/acentos."""

    encoding = "ascii"

    def __init__(self):
        self.chunks = []

    def write(self, data):
        data.encode("ascii")
        self.chunks.append(data)

    def flush(self):
        pass


class TestLogger(unittest.TestCase):
    """Testa redação de segredos, proteção Unicode, formatação ANSI e rotação de logs."""

    def test_secret_redacting_filter_masks_api_keys(self):
        filt = logger_mod.SecretRedactingFilter()
        fake_key = "AIza" + "SyD-1234567890abcdef1234567890abcdef"
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg=f"Falha ao autenticar com token {fake_key}",
            args=(),
            exc_info=None,
        )
        self.assertTrue(filt.filter(record))
        self.assertNotIn(fake_key, record.getMessage())

    def test_safe_stream_wrapper_handles_unicode_encode_error(self):
        ascii_stream = _AsciiOnlyStream()
        wrapper = logger_mod.SafeStreamWrapper(ascii_stream)
        wrapper.write("Saldo atualizado: 🚀 R$ 1.250,50")
        wrapper.flush()
        written = "".join(ascii_stream.chunks)
        self.assertIn("Saldo atualizado:", written)
        self.assertIn("R$ 1.250,50", written)

    def test_ansi_colored_formatter_includes_level_and_message(self):
        formatter = logger_mod.ANSIColoredFormatter()
        record = logging.LogRecord(
            name="services.test",
            level=logging.WARNING,
            pathname=__file__,
            lineno=1,
            msg="Aviso de teste",
            args=(),
            exc_info=None,
        )
        formatted = formatter.format(record)
        self.assertIn("[WARNING]", formatted)
        self.assertIn("[services.test]", formatted)
        self.assertIn("Aviso de teste", formatted)

    def test_get_logger_creates_file_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_logs = Path(tmp_dir)
            logger_name = "unit_test_cat.unit_test_mod"
            existing = logging.getLogger(logger_name)
            existing.handlers.clear()
            existing.filters.clear()

            with patch.object(logger_mod, "LOGS_DIR", tmp_logs):
                log1 = logger_mod.get_logger("unit_test_cat", "unit_test_mod")
                handler_count = len(log1.handlers)
                self.assertGreaterEqual(handler_count, 2)

                # Chamada repetida não deve duplicar handlers
                log2 = logger_mod.get_logger("unit_test_cat", "unit_test_mod")
                self.assertIs(log1, log2)
                self.assertEqual(len(log2.handlers), handler_count)

                log1.info("Evento de auditoria gravado com sucesso")
                for h in log1.handlers:
                    h.flush()
                    h.close()
                log1.handlers.clear()

            log_file = tmp_logs / "unit_test_cat" / "unit_test_mod.log"
            self.assertTrue(log_file.exists())
            content = log_file.read_text(encoding="utf-8")
            self.assertIn("Evento de auditoria gravado com sucesso", content)


if __name__ == "__main__":
    unittest.main()
