import unittest
from unittest.mock import MagicMock

from src.services.data_loader import (
    clean_currency,
    find_native_table_last_row,
    insert_into_native_table,
)


class TestDataLoader(unittest.TestCase):
    def test_clean_currency_formats(self):
        self.assertAlmostEqual(clean_currency("R$ 1.250,50"), 1250.50)
        self.assertAlmostEqual(clean_currency("$ 100.25"), 100.25)
        self.assertAlmostEqual(clean_currency("-R$ 45,90"), -45.90)
        self.assertAlmostEqual(clean_currency(320.75), 320.75)
        self.assertEqual(clean_currency(""), 0.0)
        self.assertEqual(clean_currency(None), 0.0)

    def test_find_native_table_last_row(self):
        self.assertEqual(find_native_table_last_row([]), 0)
        self.assertEqual(find_native_table_last_row([["ColA", "ColB"]]), 1)

        sheet_rows = [
            ["Data", "Nome", "Valor"],
            ["01/01/2026", "Mercado", "100,00"],
            ["02/01/2026", "Farmacia", "50,00"],
            ["", "", ""],
            ["", "", ""],
            ["", "", ""],
            ["", "", ""],
            ["Anotacao solta", "", ""],
        ]
        # Deve parar antes das 4 linhas vazias, retornando a linha 3 (1-indexed)
        self.assertEqual(find_native_table_last_row(sheet_rows, max_empty_gap=3), 3)

    def test_insert_into_native_table_sanitizes_formula_injection(self):
        ws = MagicMock()
        ws.get_all_values.return_value = [["Data", "Nome", "Valor"]]
        spreadsheet = MagicMock()
        spreadsheet.worksheet.return_value = ws

        inserted = insert_into_native_table(
            spreadsheet,
            "Despesas",
            [["01/05/2026", "=HYPERLINK(\"http://evil\")", "100,00"]],
        )
        self.assertEqual(inserted, 1)
        ws.insert_rows.assert_called_once()
        sent_rows = ws.insert_rows.call_args[0][0]
        self.assertTrue(str(sent_rows[0][1]).startswith("'="))

    def test_insert_into_native_table_empty_or_none(self):
        self.assertEqual(insert_into_native_table(None, "Despesas", [["a"]]), 0)
        self.assertEqual(insert_into_native_table(MagicMock(), "Despesas", []), 0)


if __name__ == "__main__":
    unittest.main()
