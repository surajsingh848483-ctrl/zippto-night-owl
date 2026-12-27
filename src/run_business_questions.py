"""Run one question or rebuild the 12-row Markdown, CSV and Excel answer tables."""
import argparse
import csv
import os
import re
from pathlib import Path

import duckdb
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/processed/zippto.duckdb"
SQL = ROOT / "sql/business_questions.sql"

# Regression checks for v1.1 only. Report values always come from the SQL query.
EXPECTED = {
    1: [(316981,)],
    2: [(1, "Bengaluru", 32123771.74), (2, "Mumbai", 29164027.49),
        (3, "Gurugram", 17017372.66), (4, "Hyderabad", 16815852.52)],
    3: [(16.8904,)],
    4: [("Night", 475.08), ("Day", 575.30)],
    5: [("Night", 80.3122), ("Day", 66.584)],
    6: [("Night", -21.5218), ("Day", 97.1743)],
    7: [("Hyderabad", -52.1431)],
    8: [(7687, 8968, 85.7159)],
    9: [("Night", 2.7188), ("Day", 1.8104)],
    10: [(3702,)], 11: [(102224,)], 12: [(0.746706, 0.650129, 14.855)]
}


def answer_text(q, rows):
    r = rows[0]
    if q in (1, 10, 11):
        return f"{r[0]:,}"
    if q == 2:
        return "\n".join(f"{rank}. {city}  ₹{gmv:,.2f}" for rank, city, gmv in rows)
    if q == 3:
        return f"{r[0]:.4f}%"
    if q in (4, 6, 7):
        digits = 2 if q == 4 else 4
        return "\n".join(f"{name}  ₹{amount:,.{digits}f}" for name, amount in rows)
    if q in (5, 9):
        return "\n".join(f"{band}  {rate:.4f}%" for band, rate in rows)
    if q == 8:
        return f"{r[0]:,} of {r[1]:,} buyers\n{r[2]:.4f}%"
    return f"Free  {r[0]:.6f}\nControl  {r[1]:.6f}\nLift  {r[2]:+.4f}%"


def export(rows):
    out = ROOT / "outputs" / "business_questions"
    out.mkdir(parents=True, exist_ok=True)
    report = ROOT / "reports" / "business_answers.md"
    report.parent.mkdir(exist_ok=True)
    headers = ["No.", "Business question", "Answer", "DuckDB SQL"]
    with (out / "answer_table.csv").open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([headers, *rows])
    md = ["# Zippto Night Owl | Business answers", "",
          "Launch period runs from 28 September through 22 November 2026 IST. "
          "Night covers 00:00 to just before 04:00. Amounts are in INR. "
          "Q1 covers all 16 weeks. Q10 and Q11 use the raw file.", "",
          "Run Phase 3 and Phase 4 before executing the SQL from the repository root. "
          "The margin ledger includes fixed costs even for empty store-nights.", "",
          "| No. | Question | Answer | DuckDB SQL |", "|---:|---|---|---|"]
    book = Workbook()
    sheet = book.active
    sheet.title = "Business answers"
    sheet.freeze_panes = "C2"
    sheet.sheet_view.showGridLines = False
    sheet.append(headers)
    for col, width in zip("ABCD", (7, 38, 35, 110)):
        sheet.column_dimensions[col].width = width
    for q, title, answer, sql in rows:
        sheet.append([q, title, answer, sql])
        code = "<br>".join("`" + line.strip() + "`" for line in sql.splitlines() if line.strip())
        md.append(f"| {q} | {title} | {answer.replace(chr(10), '<br>')} | {code} |")
        sheet.row_dimensions[q+1].height = max(85, 16 * (sql.count("\n") + 3))
    sheet.row_dimensions[1].height = 26
    for row in sheet:
        for cell in row:
            head = cell.row == 1
            cell.fill = PatternFill("solid", fgColor="15334B" if head else
                                    ("EAF5F5" if cell.row % 2 == 0 else "F7F9FC"))
            cell.font = Font(name="Consolas" if cell.column == 4 and not head else "Calibri",
                             size=10 if cell.column == 4 else 11, bold=head or cell.column == 3,
                             color="FFFFFF" if head else ("00675E" if cell.column == 3 else "183349"))
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    sheet.auto_filter.ref = sheet.dimensions
    xlsx = out / "answer_table.xlsx"
    book.save(xlsx)
    report.write_text("\n".join(md) + "\n", encoding="utf-8")
    with_check = load_workbook(xlsx, read_only=True)
    if list(with_check.active.values)[1:] != rows:
        raise RuntimeError("Workbook did not preserve all answers and queries.")
    with_check.close()
    print(f"Verified 12 answers and SQL queries. Saved reports in {out} and {report}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", type=int, choices=range(1, 13), help="Run a single query")
    args = parser.parse_args()
    os.chdir(ROOT)  # Resolve raw CSV paths from the project root.
    if not DB.is_file():
        raise SystemExit("Run src/data_cleaning.py followed by src/unit_economics.py first.")
    parts = re.split(r"^-- Q(\d{2}) \| (.+)$", SQL.read_text(encoding="utf-8-sig"), flags=re.M)
    questions = [(int(parts[i]), parts[i+1], parts[i+2].strip()) for i in range(1, len(parts), 3)]
    if [q[0] for q in questions] != list(range(1, 13)):
        raise SystemExit("Keep the 12 SQL headers in order, from -- Q01 | through -- Q12 |.")
    answers = []
    with duckdb.connect(str(DB), read_only=True) as db:
        for q, title, sql in questions:
            if args.question and args.question != q:
                continue
            rows = db.execute(sql).fetchall()  # Execute the SQL in the file, without editing the database.
            if rows != EXPECTED[q]:
                raise ValueError(f"Q{q} differs from v1.1 checks. Actual {rows}, expected {EXPECTED[q]}")
            answer = answer_text(q, rows)
            print(f"\nQ{q:02d}  {title}\n{answer}")
            answers.append((q, title, answer, sql))
    if not args.question:
        export(answers)


if __name__ == "__main__":
    main()
