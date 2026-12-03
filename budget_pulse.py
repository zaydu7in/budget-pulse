"""Собирает месячный отчёт о расходах из двух CSV-файлов."""

import argparse
import csv
import re
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

AMOUNT = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,2})?")
CATEGORY = re.compile(r"[^\W_][\w -]{0,63}")
REPORT_FIELDS = ("category", "transactions", "spent_rub", "limit_rub", "balance_rub", "status")
STATUS_LABELS = {
    "within": "В пределах лимита",
    "at_limit": "Лимит исчерпан",
    "over": "Перерасход",
    "unbudgeted": "Без лимита",
}


@dataclass(frozen=True)
class CategoryTotal:
    name: str
    count: int
    spent: int
    limit: int | None

    @property
    def balance(self) -> int | None:
        return None if self.limit is None else self.limit - self.spent

    @property
    def status(self) -> str:
        if self.limit is None:
            return "unbudgeted"
        if self.spent > self.limit:
            return "over"
        if self.spent == self.limit:
            return "at_limit"
        return "within"


def csv_rows(path: Path, fields: tuple[str, ...]) -> Iterator[tuple[str, dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        try:
            if reader.fieldnames != list(fields):
                raise ValueError(f"{path}: ожидается заголовок {','.join(fields)}")
            for row in reader:
                location = f"{path}:{reader.line_num}"
                if None in row or None in row.values():
                    raise ValueError(f"{location}: неверное количество полей")
                yield location, {key: value.strip() for key, value in row.items()}
        except csv.Error as error:
            raise ValueError(f"{path}:{reader.line_num}: некорректный CSV ({error})") from error


def parse_amount(value: str, location: str) -> int:
    if not AMOUNT.fullmatch(value):
        raise ValueError(f"{location}: сумма должна быть в формате 1234.56")
    rubles, _, fraction = value.partition(".")
    return int(rubles) * 100 + int(fraction.ljust(2, "0"))


def parse_category(value: str, location: str) -> str:
    if not CATEGORY.fullmatch(value):
        raise ValueError(f"{location}: недопустимое название категории {value!r}")
    return value


def parse_day(value: str, location: str) -> date:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError(f"{location}: ожидается календарная дата ГГГГ-ММ-ДД")


def read_limits(path: Path) -> dict[str, int]:
    limits = {}
    for location, row in csv_rows(path, ("category", "limit")):
        category = parse_category(row["category"], location)
        if category in limits:
            raise ValueError(f"{location}: лимит для категории {category!r} уже задан")
        limits[category] = parse_amount(row["limit"], location)
    return limits


def summarize(expenses: Path, limits: dict[str, int], month: date) -> list[CategoryTotal]:
    spent: defaultdict[str, int] = defaultdict(int)
    counts: defaultdict[str, int] = defaultdict(int)
    for location, row in csv_rows(expenses, ("date", "category", "amount")):
        day = parse_day(row["date"], location)
        category = parse_category(row["category"], location)
        amount = parse_amount(row["amount"], location)
        if amount == 0:
            raise ValueError(f"{location}: расход должен быть больше нуля")
        if day.replace(day=1) == month:
            spent[category] += amount
            counts[category] += 1
    return [
        CategoryTotal(name, counts[name], spent[name], limits.get(name))
        for name in sorted(limits.keys() | spent.keys())
    ]


def rubles(kopecks: int | None, empty: str = "") -> str:
    if kopecks is None:
        return empty
    whole, fraction = divmod(abs(kopecks), 100)
    sign = "-" if kopecks < 0 else ""
    return f"{sign}{whole}.{fraction:02d}"


def markdown_report(month: str, totals: list[CategoryTotal]) -> str:
    spent = sum(row.spent for row in totals)
    count = sum(row.count for row in totals)
    over = sum(row.status == "over" for row in totals)
    unbudgeted = sum(row.spent for row in totals if row.limit is None)
    lines = [
        f"# Расходы за {month}",
        "",
        f"- Всего расходов: **{rubles(spent)} ₽** ({count} операций)",
        f"- Категорий с перерасходом: **{over}**",
        f"- Расходы по категориям без лимита: **{rubles(unbudgeted)} ₽**",
        "",
        "| Категория | Операции | Расходы, ₽ | Лимит, ₽ | Остаток, ₽ | Статус |",
        "| :--- | ---: | ---: | ---: | ---: | :--- |",
    ]
    for row in totals:
        category = row.name.replace("_", r"\_")
        limit = rubles(row.limit, "—")
        balance = rubles(row.balance, "—")
        lines.append(
            f"| {category} | {row.count} | {rubles(row.spent)} | {limit} | "
            f"{balance} | {STATUS_LABELS[row.status]} |"
        )
    if not totals:
        lines.extend(["", "За этот месяц нет операций. Лимиты отсутствуют."])
    return "\n".join(lines) + "\n"


def write_reports(directory: Path, month: str, totals: list[CategoryTotal]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    markdown_path = directory / "report.md"
    csv_path = directory / "categories.csv"
    markdown_path.write_text(markdown_report(month, totals), encoding="utf-8", newline="\n")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(REPORT_FIELDS)
        writer.writerows(
            (row.name, row.count, rubles(row.spent), rubles(row.limit), rubles(row.balance), row.status)
            for row in totals
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Формирует месячный отчёт о расходах в рублях.")
    parser.add_argument("--month", required=True, help="месяц в формате ГГГГ-ММ")
    parser.add_argument("--expenses", required=True, type=Path, help="CSV с расходами")
    parser.add_argument("--limits", required=True, type=Path, help="CSV с месячными лимитами")
    parser.add_argument("--output", required=True, type=Path, help="папка для двух файлов отчёта")
    args = parser.parse_args(argv)
    try:
        month = parse_day(f"{args.month}-01", "--month (ГГГГ-ММ)")
        limits = read_limits(args.limits)
        totals = summarize(args.expenses, limits, month)
        input_paths = {args.expenses.resolve(), args.limits.resolve()}
        for output_name in ("report.md", "categories.csv"):
            if (args.output / output_name).resolve() in input_paths:
                raise ValueError("файл отчёта совпадает с входным файлом")
        write_reports(args.output, args.month, totals)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    print(f"{args.month}: отчёт готов, категорий: {len(totals)}. Папка: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
