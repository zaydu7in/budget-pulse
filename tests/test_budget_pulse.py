import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from budget_pulse import parse_amount, read_limits, rubles

ROOT = Path(__file__).resolve().parents[1]


class AmountTests(unittest.TestCase):
    def test_exact_kopecks(self):
        self.assertEqual(parse_amount("0.10", "test") + parse_amount("0.2", "test"), 30)
        self.assertEqual(parse_amount("1234", "test"), 123400)
        self.assertEqual(rubles(-30), "-0.30")

    def test_rejects_non_currency_values(self):
        for value in ("", "-12", "NaN", "1e2", "1.001", "12,50", "１２"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "сумма"):
                parse_amount(value, "test")

    def test_duplicate_limit_reports_source_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "limits.csv"
            path.write_text("category,limit\nКафе,50\nКафе,100\n", encoding="utf-8-sig")
            with self.assertRaisesRegex(ValueError, r"limits\.csv:3.*уже задан"):
                read_limits(path)


class ReportTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)
        self.output = self.workspace / "report"

    def cli(self, month="2026-11", expenses=None, limits=None):
        return subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(ROOT / "budget_pulse.py"),
                "--month",
                month,
                "--expenses",
                str(expenses or ROOT / "data/expenses.csv"),
                "--limits",
                str(limits or ROOT / "data/limits.csv"),
                "--output",
                str(self.output),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def rows(self):
        with (self.output / "categories.csv").open(encoding="utf-8-sig", newline="") as source:
            return {row["category"]: row for row in csv.DictReader(source)}

    def test_sample_reports_and_month_filter(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("12749.70 ₽", (self.output / "report.md").read_text(encoding="utf-8"))
        expected = {
            "Здоровье": ("0", "0.00", "1000.00", "1000.00", "within"),
            "Кафе": ("3", "2035.60", "1800.00", "-235.60", "over"),
            "Подарки": ("1", "849.90", "", "", "unbudgeted"),
            "Продукты": ("3", "8164.20", "9000.00", "835.80", "within"),
            "Связь": ("1", "500.00", "500.00", "0.00", "at_limit"),
            "Транспорт": ("3", "1200.00", "1500.00", "300.00", "within"),
        }
        fields = ("transactions", "spent_rub", "limit_rub", "balance_rub", "status")
        actual = {name: tuple(row[field] for field in fields) for name, row in self.rows().items()}
        self.assertEqual(actual, expected)

    def test_month_without_transactions_keeps_limits(self):
        result = self.cli(month="2026-09")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["spent_rub"] == "0.00" for row in rows.values()))

    def test_invalid_calendar_date_fails_before_output(self):
        expenses = self.workspace / "bad.csv"
        expenses.write_text("date,category,amount\n2026-11-31,Кафе,50.00\n", encoding="utf-8")
        result = self.cli(expenses=expenses)
        self.assertEqual(result.returncode, 2)
        self.assertIn("bad.csv:2", result.stderr)
        self.assertIn("календарная дата", result.stderr)
        self.assertFalse(self.output.exists())

    def test_invalid_month_fails(self):
        result = self.cli(month="2026-00")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--month", result.stderr)

    def test_wrong_column_count_fails_with_location(self):
        expenses = self.workspace / "bad.csv"
        expenses.write_text("date,category,amount\n2026-11-01,Кафе\n", encoding="utf-8")
        result = self.cli(expenses=expenses)
        self.assertEqual(result.returncode, 2)
        self.assertIn("bad.csv:2", result.stderr)
        self.assertIn("количество полей", result.stderr)


if __name__ == "__main__":
    unittest.main()
