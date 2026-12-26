import csv
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ENTRY = "2024-01-31\nexpense\nfood\n15000\n점심, A\nmeal, work\n"


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tx = self.root / "transactions.jsonl"

    def cli(self, args, data="", fail=False):
        result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                 str(self.root), *args.split()], input=data,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode != 0, fail, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        if fail:
            self.assertIn("[힌트]", result.stderr)
        return result.stdout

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
        cases = [(["list"], 0), (["list", "-limit", "0"], 2),
                 (["import", "-from", str(self.root / "missing.csv")], 3),
                 (["delete", "-id", "secret-id"], 2)]
        for args, code in cases:
            result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                     str(self.root), "-verbose", *args],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertIn("[로그]", result.stderr)
            self.assertNotIn("secret-id", result.stderr)
            self.assertNotIn("[로그]", result.stdout)
        (self.root / ".budget.lock").mkdir()
        result = subprocess.run([sys.executable, "-m", "budget_app", "-data-dir",
                                 str(self.root), "list"], capture_output=True)
        self.assertEqual(result.returncode, 4)

    def test_restore_after_delete(self):
        key = self.cli("add", ENTRY).split("id=")[1].strip()
        self.cli("backup")
        self.cli(f"delete -id {key}")
        restored = self.root / "restored"
        with zipfile.ZipFile(next(self.root.glob("*.zip"))) as archive:
            archive.extractall(restored)
        self.assertIn(key, self.cli(f"list -data-dir {restored}"))
        self.assertNotIn(key, self.cli("list"))
