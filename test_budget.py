import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from pathlib import Path

from budget_app.cli import guarded
from budget_app.model import Transaction
from budget_app.service import newest

ENTRY = "2024-01-31\nexpense\nfood\n15000\n점심, A\nmeal, work\n"


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tx = self.root / "transactions.jsonl"

    def run_cli(self, args, data="", fail=False):
        result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                 str(self.root), *args.split()], input=data,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode != 0, fail, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        if fail:
            self.assertIn("[힌트]", result.stderr)
        return result

    def cli(self, args, data="", fail=False):
        return self.run_cli(args, data, fail).stdout

    def test_crud(self):
        key = self.cli("add", ENTRY).split("id=")[1].strip()
        self.cli(f"update --id {key} -amount 20 -memo new")
        self.assertIn("20 | new", self.cli("list"))
        before = self.tx.read_bytes()
        for args in ("delete -id bad", "update -id bad -amount 2",
                     f"update -id {key} -amount 0", "category remove food"):
            self.cli(args, fail=True)
            self.assertEqual(before, self.tx.read_bytes())
        self.cli(f"delete --id {key}")
        self.assertIn("데이터 없음", self.cli("list"))

    def test_search(self):
        self.cli("add", ENTRY)
        self.cli("add", ENTRY.replace("31", "01").replace("점심", "저녁"))
        self.assertNotIn("저녁", self.cli("list --limit 1"))
        result = self.cli("search -from 2024-01-31 --to 2024-01-31 -category food "
                          "-type expense -q 점심 -tag work")
        self.assertIn("점심", result)
        self.assertNotIn("저녁", result)
        self.assertIn("데이터 없음", self.cli("search -tag me"))

    def test_summary(self):
        self.cli("add", ENTRY)
        self.cli("add", ENTRY.replace("expense", "income").replace("15000", "20000"))
        self.cli("budget set --month 2024-01 --amount 10000")
        result = self.cli("summary -month 2024-01 -top 1")
        for label in ("잔액: 5000", "150.0%", "예산 초과", "1) food 15000"):
            self.assertIn(label, result)
        self.assertIn("데이터 없음", self.cli("summary -month 2024-02"))

    def test_csv(self):
        self.cli("add", ENTRY)
        path = self.root / "out.csv"
        self.cli(f"export --out {path}", fail=True)
        self.cli(f"export -out {path} -month 2024-01")
        with path.open(encoding="utf8") as stream:
            self.assertEqual(next(csv.DictReader(stream))["tags"], "meal,work")
        self.assertIn("imported=1", self.cli(f"import --from {path}"))
        before = self.tx.read_bytes()
        with path.open("a") as stream:
            stream.write("2024-01-31,expense,food,-1,,\n")
        self.cli(f"import -from {path}", fail=True)
        self.assertEqual(before, self.tx.read_bytes())

    def test_csv_schema_rules(self):
        minimal = self.root / "minimal.csv"
        minimal.write_text("date,type,category,amount\n"
                           "2024-01-05,expense,food,1200\n", encoding="utf-8")
        self.assertIn("imported=1", self.cli(f"import -from {minimal}"))
        self.assertIn("1200", self.cli("list -limit 1"))
        header_only = self.root / "header_only.csv"
        header_only.write_text("date,type,category,amount\n", encoding="utf-8")
        self.assertIn("imported=0", self.cli(f"import -from {header_only}"))
        before = self.tx.read_bytes()
        extra = self.root / "extra.csv"
        extra.write_text("date,type,category,amount,unknown\n"
                         "2024-01-06,expense,food,100,x\n", encoding="utf-8")
        result = self.run_cli(f"import -from {extra}", fail=True)
        self.assertIn("CSV 헤더", result.stderr)
        self.assertEqual(before, self.tx.read_bytes())

    def test_validation(self):
        for bad in ("2024-02-31", "2024-1-01", "2023-02-29"):
            self.cli("add", bad+"\n", True)
        for old, new in (("expense", "bad"), ("food", "unknown"), ("15000", "0")):
            self.cli("add", ENTRY.replace(old, new), True)
        self.assertEqual(self.tx.read_bytes(), b"")

    def test_category(self):
        self.cli("category add", "교육\n")
        self.assertIn("교육", self.cli("category list"))
        self.cli("category remove -name 교육")
        self.assertNotIn("교육", self.cli("category list"))

    def test_category_in_use_is_blocked(self):
        self.cli("add", ENTRY)
        cats = self.root / "categories.jsonl"
        before = cats.read_bytes()
        result = self.run_cli("category remove food", fail=True)
        self.assertIn("사용 중인 카테고리", result.stderr)
        self.assertIn("[힌트]", result.stderr)
        self.assertEqual(before, cats.read_bytes())
        duplicate = self.run_cli("category add food", fail=True)
        self.assertIn("중복", duplicate.stderr)

    def test_restart_persistence_and_budget_flow(self):
        key = self.cli("add", ENTRY).split("id=")[1].strip()
        self.cli("budget set --month 2024-01 --amount 200000")
        result = self.cli("budget get -month 2024-01")
        self.assertEqual(result.strip(), "2024-01 예산 200000원")
        self.assertFalse(result.startswith(" "))
        self.assertEqual(self.cli("budget get -month 2024-02").strip(),
                         "2024-02 예산 미설정")
        budget_rows = [json.loads(line) for line in
                       (self.root / "budgets.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(budget_rows, [{"month": "2024-01", "amount": 200000}])
        # Every call is a fresh process, so reading back proves restart persistence.
        self.assertIn(key, self.cli("list"))
        summary = self.cli("summary -month 2024-01 -top 3")
        self.assertIn("예산: 200000원 (사용률 7.5%)", summary)
        for name in ("transactions.jsonl", "categories.jsonl",
                     "budgets.jsonl", "recurring.jsonl"):
            self.assertTrue((self.root / name).exists(), name)
        self.cli("budget set --month 2024-01 --amount 10000")
        self.assertIn("예산 초과 5000원", self.cli("summary -month 2024-01"))

    def test_newest_limit_matches_full_order(self):
        rows = [
            Transaction("1", "2024-01-01", "expense", "food", 100),
            Transaction("2", "2024-01-03", "expense", "food", 200),
            Transaction("3", "2024-01-03", "expense", "food", 300),
            Transaction("4", "2024-01-02", "expense", "food", 400),
            Transaction("5", "2024-01-03", "expense", "food", 500),
        ]
        full = list(newest(rows, None))
        self.assertEqual([t.id for t in full], ["5", "3", "2", "4", "1"])
        for limit in (1, 2, 3, 5, 10):
            self.assertEqual(list(newest(rows, limit)), full[:limit])
        self.assertEqual(list(newest([], 5)), [])

    def test_recurring_backup(self):
        self.cli("recurring add", ENTRY)
        for _ in range(2):
            self.cli("recurring generate -month 2024-02")
        self.assertEqual(self.cli("list").count("2024-02-29"), 1)
        self.cli("backup")
        with zipfile.ZipFile(next(self.root.glob("*.zip"))) as archive:
            self.assertEqual(archive.read(self.tx.name), self.tx.read_bytes())

    def test_corruption(self):
        self.cli("add", ENTRY)
        before = self.tx.read_bytes() + b"{"
        self.tx.write_bytes(before)
        self.cli("add", ENTRY, True)
        self.assertEqual(before, self.tx.read_bytes())
        before = self.tx.read_bytes() + b'{"id":"broken"}\n'
        self.tx.write_bytes(before)
        result = self.run_cli("list", fail=True)
        self.assertIn("행 손상", result.stderr)
        self.assertIn("백업", result.stderr)
        self.assertEqual(before, self.tx.read_bytes())

    def test_concurrent_change(self):
        from budget_app.storage import ledger_lock
        key = self.cli("add", ENTRY).split("id=")[1].strip()
        before = self.tx.read_bytes()
        with ledger_lock(self.root):
            for cmd in ("update -amount 10", "delete"):
                self.cli(f"{cmd} -id {key}", fail=True)
        self.assertEqual(before, self.tx.read_bytes())
        self.cli(f"update -amount 10 -id {key}")
        self.assertIn("10 | 점심", self.cli("list"))

    def test_codes_and_logs(self):
        bad_header = self.root / "bad_header.csv"
        bad_header.write_text("date,type\n2024-01-01,expense\n", encoding="utf-8")
        cases = [(["list"], "", 0), (["list", "-limit", "0"], "", 2),
                 (["import", "-from", str(self.root / "missing.csv")], "", 3),
                 (["delete", "-id", "secret-id"], "", 2),
                 (["import", "-from", str(bad_header)], "", 2),
                 (["add"], "", 130)]
        for args, data, code in cases:
            result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                     str(self.root), "-verbose", *args],
                                    input=data, capture_output=True, text=True)
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertIn("[로그]", result.stderr)
            self.assertNotIn("secret-id", result.stderr)
            self.assertNotIn("[로그]", result.stdout)
        help_result = subprocess.run([sys.executable, "-m", "budget_app", "-help"],
                                     capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("add", help_result.stdout)
        (self.root / ".budget.lock").mkdir()
        result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                 str(self.root), "list"], capture_output=True)
        self.assertEqual(result.returncode, 4)

    def test_unexpected_error_code_and_direct_guarded(self):
        @guarded
        def boom():
            raise RuntimeError("boom")

        buffer = io.StringIO()
        with redirect_stderr(buffer):
            code = boom()
        self.assertEqual(code, 1)
        self.assertIn("[오류] boom", buffer.getvalue())
        self.assertIn("[힌트]", buffer.getvalue())
        self.assertNotIn("Traceback", buffer.getvalue())

    def test_restore_after_delete(self):
        key = self.cli("add", ENTRY).split("id=")[1].strip()
        self.cli("backup")
        self.cli(f"delete -id {key}")
        restored = self.root / "restored"
        with zipfile.ZipFile(next(self.root.glob("*.zip"))) as archive:
            archive.extractall(restored)
        self.assertIn(key, self.cli(f"list -data-dir {restored}"))
        self.assertNotIn(key, self.cli("list"))
