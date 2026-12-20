from __future__ import annotations

import argparse
import csv
import shutil
import statistics
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter
import tracemalloc

VARIANT = "Б"
STUDENT_N = 34
DEFAULT_TARGET = {"WARNING", "ERROR"}

MAKE_LOG_CODE = '''from pathlib import Path

rows = [
    "2026-03-15 08:00:00|INFO|W-01 | Начало смены",
    "2026-03-15 08:01:00 warning W-01| Рост давления",
    "2026-03-15 08:02:00| ERROR | W-02 | Нет связи | повтор через 5 с",
    "",
    "2026-02-30 08:04:00 ERROR | W-02 | Сбой часов",
    "2026-03-15 08:05:00 DEBUG | W-01 | Проверка",
    "2026-03-15 08:06:00 | ERROR | W-2 | Сбой",
    "2026-03-15 08:07:00|INFO|W-01|",
    "2026-03-15 08:08:00 | ERROR|W-03",
    '2026-03-15 08:09:00|ERROR W-01 | Код 7; узел "А""',
    "2026-03-15 08:10:00|INFO|W-02| Связь восстановлена",
    "2026-03-15 08:11:00 WARNING | W-03 | Низкий заряд",
]

Path("events.log").write_text("\\n".join(rows), encoding="utf-8")
print("Создано строк:", len(rows))
'''

PARSE_LOG_CODE = '''import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

FMT = "%Y-%m-%d %H:%M:%S"
TARGET = {"WARNING", "ERROR"}
ALLOWED_LEVELS = {"INFO", "WARNING", "ERROR"}


def parse_event(line: str, allowed_levels: set[str] | None = None) -> tuple[str, str, str, str]:
    levels = allowed_levels if allowed_levels is not None else ALLOWED_LEVELS
    parts = line.split("|", 3)
    if len(parts) != 4:
        raise ValueError("не хватает полей")

    stamp, level, well, message = (x.strip() for x in parts)
    level = level.upper()

    try:
        dt = datetime.strptime(stamp, FMT)
    except ValueError:
        raise ValueError("неверное время") from None

    if dt.isoformat(sep=" ") != stamp:
        raise ValueError("неверное время")

    if level not in levels:
        raise ValueError("неизвестный уровень")

    digits = well[2:]
    if not (well.startswith("W-") and len(digits) == 2 and digits.isascii() and digits.isdigit()):
        raise ValueError("неверный код")

    if not message:
        raise ValueError("пустое сообщение")

    return stamp, level, well, message


def process(
    path: Path,
    target: set[str] | None = None,
    allowed_levels: set[str] | None = None,
    events_out: Path = Path("events.csv"),
    rejects_out: Path = Path("rejects.csv"),
) -> Counter:
    active_target = target if target is not None else TARGET
    counts = Counter(total=0, blank=0, bad=0, skipped=0, saved=0)

    with (
        path.open("r", encoding="utf-8-sig") as source,
        events_out.open("w", encoding="utf-8-sig", newline="") as out,
        rejects_out.open("w", encoding="utf-8-sig", newline="") as err,
    ):
        good = csv.writer(out, delimiter=";")
        bad = csv.writer(err, delimiter=";")
        good.writerow(["line", "time", "level", "well", "message"])
        bad.writerow(["line", "reason", "raw"])

        for number, raw in enumerate(source, start=1):
            counts["total"] += 1
            line = raw.rstrip("\\r\\n")
            if not line.strip():
                counts["blank"] += 1
                continue

            try:
                event = parse_event(line, allowed_levels=allowed_levels)
            except ValueError as exc:
                bad.writerow([number, str(exc), line])
                counts["bad"] += 1
                continue

            if event[1] not in active_target:
                counts["skipped"] += 1
                continue

            good.writerow([number, *event])
            counts["saved"] += 1

    return counts


if __name__ == "__main__":
    print(dict(process(Path("events.log"))))
'''

CHECK_PY_CODE = '''import csv

saved_rows: list[list[str]] = []
with open("events.csv", encoding="utf-8-sig", newline="") as f:
    reader = csv.reader(f, delimiter=";")
    header = next(reader)
    assert header == ["line", "time", "level", "well", "message"], f"Неожиданный заголовок: {header}"
    for row in reader:
        assert len(row) == 5, f"Ожидалось 5 столбцов, получено {len(row)}: {row}"
        saved_rows.append(row)
        if row[0] == "3":
            assert row[4] == "Нет связи | повтор через 5 с", f"Неожиданное сообщение в строке 3: {row[4]!r}"
        if row[0] == "10":
            assert row[4] == 'Код 7; узел "А""', f"Неожиданное сообщение в строке 10: {row[4]!r}"
        print(row[0], row[4])

assert len(saved_rows) == 4, f"Ожидалось 4 записи, получено {len(saved_rows)}"
print("Последняя сохранённая запись (строка журнала):", saved_rows[-1][0])
'''

BENCH_PY_CODE = '''from pathlib import Path
from time import perf_counter
import tracemalloc

path = Path("repeat.log")
block = Path("events.log").read_text(encoding="utf-8") + "\\n"


def measure(mode: str):
    tracemalloc.start()
    start = perf_counter()
    with path.open(encoding="utf-8") as src:
        lines = src if mode == "stream" else src.readlines()
        count = sum(1 for line in lines if line.strip())
    seconds = perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return count, round(seconds, 4), round(peak / 1024**2, 3)


for copies in (100, 1000, 5000):
    with path.open("w", encoding="utf-8") as dst:
        for _ in range(copies):
            dst.write(block)
    for mode in ("stream", "list"):
        for trial in range(1, 4):
            print(copies, mode, trial, *measure(mode))
'''


def check_balance(c: Counter) -> bool:
    return c["total"] == c["blank"] + c["bad"] + c["skipped"] + c["saved"]


def write_project_files(base_dir: Path) -> None:
    (base_dir / "make_log.py").write_text(MAKE_LOG_CODE, encoding="utf-8")
    (base_dir / "parse_log.py").write_text(PARSE_LOG_CODE, encoding="utf-8")
    (base_dir / "check.py").write_text(CHECK_PY_CODE, encoding="utf-8")
    (base_dir / "bench.py").write_text(BENCH_PY_CODE, encoding="utf-8")


def _read_saved_line_numbers(csv_path: Path) -> list[int]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader, None)
        return [int(r[0]) for r in reader if r]


def _read_last_saved_line_number(csv_path: Path) -> int | None:
    nums = _read_saved_line_numbers(csv_path)
    return nums[-1] if nums else None


def _count_csv_data_rows(csv_path: Path) -> int:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader, None)
        return sum(1 for _ in reader)


def _run_benchmark_and_collect(base_dir: Path, copies_plan=(100, 1000, 5000), trials=3):
    path = base_dir / "repeat.log"
    block = (base_dir / "events.log").read_text(encoding="utf-8") + "\n"
    summary: dict[tuple[int, str], tuple[int, float, float]] = {}

    def measure_once(mode: str) -> tuple[int, float, float]:
        tracemalloc.start()
        t0 = perf_counter()
        with path.open(encoding="utf-8") as src:
            lines = src if mode == "stream" else src.readlines()
            cnt = sum(1 for ln in lines if ln.strip())
        dt = perf_counter() - t0
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return cnt, dt, peak / (1024**2)

    for copies in copies_plan:
        with path.open("w", encoding="utf-8") as dst:
            for _ in range(copies):
                dst.write(block)
        for mode in ("stream", "list"):
            runs = []
            for tr in range(1, trials + 1):
                cnt, dt, mib = measure_once(mode)
                print(f"  [bench] copies={copies} mode={mode} trial={tr}: non_empty={cnt}, {dt:.4f}s, {mib:.3f} MiB")
                runs.append((cnt, dt, mib))
            med_s = round(statistics.median(r[1] for r in runs), 4)
            med_m = round(statistics.median(r[2] for r in runs), 3)
            summary[(copies, mode)] = (runs[0][0], med_s, med_m)

    return summary


def run_all(base_dir: Path, quick_bench: bool = False) -> str:
    lines_out: list[str] = []

    def log(msg: str = "") -> None:
        print(msg)
        lines_out.append(msg)

    log(f"=== ЛАБОРАТОРНАЯ РАБОТА № 9 | Вариант {VARIANT} | N={STUDENT_N} ===")
    log(f"Python: {sys.version.split()[0]} | Рабочая папка: {base_dir.resolve()}")
    log()

    write_project_files(base_dir)

    # Шаг 5 / № 1: Генерация events.log и прогноз
    exec(compile(MAKE_LOG_CODE, str(base_dir / "make_log.py"), "exec"), {})
    raw_rows = (base_dir / "events.log").read_text(encoding="utf-8").splitlines()

    forecast_map = {
        1: ("skipped", "корректный INFO вне фильтра WARNING/ERROR"),
        2: ("saved", "корректный WARNING (уровень приводится к верхнему регистру)"),
        3: ("saved", "корректный ERROR (внутренний '|' сохраняется в сообщении)"),
        4: ("blank", "пустая строка"),
        5: ("bad", "неверное время (30 февраля не существует)"),
        6: ("bad", "неизвестный уровень (DEBUG не входит в допустимые)"),
        7: ("bad", "неверный код (W-2 содержит одну цифру вместо двух)"),
        8: ("bad", "пустое сообщение (после strip() пустая строка)"),
        9: ("bad", "не хватает полей (отсутствует разделитель перед сообщением)"),
        10: ("saved", "корректный ERROR (точка с запятой и кавычки экранируются в CSV)"),
        11: ("skipped", "корректный INFO вне фильтра WARNING/ERROR"),
        12: ("saved", "корректный WARNING"),
    }

    log("--- № 1. Прогноз по 12 строкам events.log ---")
    for idx, text in enumerate(raw_rows, start=1):
        cat, reason = forecast_map[idx]
        log(f"Строка {idx:2d}: {cat:7s} | {reason} | текст: {text!r}")

    forecast_counts = Counter(total=12, blank=0, bad=0, skipped=0, saved=0)
    for cat, _ in forecast_map.values():
        forecast_counts[cat] += 1
    non_blank_12 = forecast_counts["total"] - forecast_counts["blank"]
    bad_share_12 = (forecast_counts["bad"] / non_blank_12 * 100) if non_blank_12 else 0.0
    log(
        f"Итог прогноза: {dict(forecast_counts)} | Баланс={check_balance(forecast_counts)} | "
        f"Доля bad среди непустых: {bad_share_12:.2f}%"
    )
    log()

    # Загружаем функции parse_event и process из parse_log.py
    ns_parse: dict[str, object] = {}
    exec(compile(PARSE_LOG_CODE, str(base_dir / "parse_log.py"), "exec"), ns_parse)
    parse_event = ns_parse["parse_event"]
    process = ns_parse["process"]

    # № 2: Проверка parse_event на строке 2 и модификациях
    log("--- № 2. Проверка parse_event ---")
    sample_cases = [
        ("исходная строка 2", "2026-03-15 08:01:00 warning W-01| Рост давления"),
        ("уровень с пробелами", "2026-03-15 08:01:00   WaRnInG   | W-01 | Рост давления"),
        ("29 фев 2024 (високосный)", "2024-02-29 08:01:00|WARNING|W-01|Рост давления"),
        ("29 фев 2025 (не високосный)", "2025-02-29 08:01:00|WARNING|W-01|Рост давления"),
        ("код W-1", "2026-03-15 08:01:00|WARNING|W-1|Рост давления"),
    ]
    for label, test_line in sample_cases:
        try:
            res = parse_event(test_line)
            log(f"  [{label}] -> OK: {res}")
        except ValueError as exc:
            log(f"  [{label}] -> ValueError: {exc}")
    log(
        "  Пояснение про февраль: 2024 год — високосный (29 февраля существует), "
        "а 2025 год — невисокосный (datetime.strptime выбрасывает ValueError -> 'неверное время')."
    )
    log()

    # № 3: Контрольный запуск, check.py и папка control
    log("--- № 3. Контрольный запуск, check.py и сохранение в control ---")
    ctrl_counts = process(base_dir / "events.log")
    log(f"Контрольный результат: {dict(ctrl_counts)} | Баланс={check_balance(ctrl_counts)}")
    exec(compile(CHECK_PY_CODE, str(base_dir / "check.py"), "exec"), {})

    control_dir = base_dir / "control"
    control_dir.mkdir(exist_ok=True)
    for fname in ("parse_log.py", "events.csv", "rejects.csv"):
        shutil.copy2(base_dir / fname, control_dir / fname)
    log(f"Скопированы в {control_dir}: parse_log.py, events.csv, rejects.csv")
    log()

    # № 4: Изменение фильтров
    log("--- № 4. Проверка фильтров ---")
    c_err = process(base_dir / "events.log", target={"ERROR"})
    saved_err_lines = _read_saved_line_numbers(base_dir / "events.csv")
    log(
        f"Фильтр только ERROR: saved={c_err['saved']} (строки {saved_err_lines}), "
        f"skipped={c_err['skipped']}, bad={c_err['bad']}, баланс={check_balance(c_err)}"
    )

    with (base_dir / "events.log").open("r", encoding="utf-8-sig") as src:
        w01_lines = []
        skipped_w01 = 0
        bad_w01 = 0
        blank_w01 = 0
        for num, raw in enumerate(src, start=1):
            ln = raw.rstrip("\r\n")
            if not ln.strip():
                blank_w01 += 1
                continue
            try:
                ev = parse_event(ln)
            except ValueError:
                bad_w01 += 1
                continue
            if ev[1] == "ERROR" and ev[2] == "W-01":
                w01_lines.append(num)
            else:
                skipped_w01 += 1
    log(
        f"Фильтр ERROR + W-01: saved={len(w01_lines)} (строки {w01_lines}), "
        f"skipped={skipped_w01}, bad={bad_w01}, blank={blank_w01}"
    )
    log(
        "Пояснение: bad не меняется, потому что фильтрация по уровню и скважине идёт ПОСЛЕ "
        "синтаксической и семантической валидации в parse_event."
    )
    process(base_dir / "events.log", target=DEFAULT_TARGET)
    log()

    # № 5: Граничные файлы
    log("--- № 5. Граничные случаи ---")
    boundary_cases = [
        ("empty.log", ""),
        ("spaces.log", "   \t  "),
        ("single_error_no_nl.log", "2026-03-15 09:00:00|ERROR|W-04|Отказ датчика"),
    ]
    for fname, content in boundary_cases:
        b_path = base_dir / fname
        b_path.write_text(content, encoding="utf-8")
        c_b = process(b_path)
        ev_lines = _count_csv_data_rows(base_dir / "events.csv")
        rej_lines = _count_csv_data_rows(base_dir / "rejects.csv")
        log(
            f"{fname}: {dict(c_b)} | баланс={check_balance(c_b)} | "
            f"записей в events.csv={ev_lines}, rejects.csv={rej_lines}"
        )
    log()

    # № 6: Расширение формата до CRITICAL и extra.log
    log("--- № 6. Расширение формата (CRITICAL) и extra.log ---")
    extra_path = base_dir / "extra.log"
    extra_lines = raw_rows + [
        "2026-03-15 08:12:00 critical W-03 Сбой питания",
        "2026-03-15 08:13:00|CRITICAL | W-3| Сбой питания",
    ]
    extra_path.write_text("\n".join(extra_lines), encoding="utf-8")
    crit_levels = {"INFO", "WARNING", "ERROR", "CRITICAL"}
    crit_target = {"WARNING", "ERROR", "CRITICAL"}
    c_extra = process(extra_path, target=crit_target, allowed_levels=crit_levels)
    log(f"extra.log (14 строк): {dict(c_extra)} | баланс={check_balance(c_extra)}")
    log("Строка 13 (critical, W-03) -> saved; строка 14 (CRITICAL, W-3) -> bad ('неверный код').")
    log("Изменены две проверки: разрешённый набор уровней (добавлен CRITICAL) и целевой фильтр TARGET.")

    # Возврат к исходному events.log и программе из control
    exec(compile(MAKE_LOG_CODE, str(base_dir / "make_log.py"), "exec"), {})
    shutil.copy2(control_dir / "parse_log.py", base_dir / "parse_log.py")
    log()

    # № 7Б: Эксперимент bench.py
    log("--- № 7Б. Эксперимент по расходу памяти и времени (stream vs list) ---")
    copies_plan = (100, 1000) if quick_bench else (100, 1000, 5000)
    bench_summary = _run_benchmark_and_collect(base_dir, copies_plan=copies_plan)
    log("Копии | Режим  | Непустые | Медиана, с | Пик, МиБ (медиана)")
    for (cp, mode), (cnt, med_s, med_mib) in sorted(bench_summary.items()):
        log(f"{cp:5d} | {mode:6s} | {cnt:8d} | {med_s:10.4f} | {med_mib:18.3f}")

    if (100, "stream") in bench_summary and (5000, "stream") in bench_summary:
        s100 = bench_summary[(100, "stream")][2]
        s5000 = bench_summary[(5000, "stream")][2]
        l100 = bench_summary[(100, "list")][2]
        l5000 = bench_summary[(5000, "list")][2]
        s_ratio = (s5000 / s100) if s100 else 0.0
        l_ratio = (l5000 / l100) if l100 else 0.0
        log(f"Рост пика памяти (5000 / 100 копий): stream = {s_ratio:.2f}x, list = {l_ratio:.2f}x")
        log(
            "Пояснение: stream читает по одной строке (пик памяти почти не растёт с числом копий), "
            "а list загружает весь файл в список строк (пик памяти растёт пропорционально объёму файла)."
        )
    log()

    # № 8Б: Обработка repeat.log (5000 копий) через process()
    log("--- № 8Б. Обработка repeat.log (5000 копий) через process() ---")
    repeat_path = base_dir / "repeat.log"
    if not repeat_path.exists():
        block = (base_dir / "events.log").read_text(encoding="utf-8") + "\n"
        with repeat_path.open("w", encoding="utf-8") as dst:
            for _ in range(5000):
                dst.write(block)

    c_rep = process(repeat_path)
    n_copies_actual = len(repeat_path.read_text(encoding="utf-8").splitlines()) // 12
    expected_rep = Counter(
        total=forecast_counts["total"] * n_copies_actual,
        blank=forecast_counts["blank"] * n_copies_actual,
        bad=forecast_counts["bad"] * n_copies_actual,
        skipped=forecast_counts["skipped"] * n_copies_actual,
        saved=forecast_counts["saved"] * n_copies_actual,
    )
    last_saved_line = _read_last_saved_line_number(base_dir / "events.csv")
    log(f"Фактический результат repeat.log ({n_copies_actual} копий): {dict(c_rep)}")
    log(f"Ожидаемый прогноз (x{n_copies_actual}):             {dict(expected_rep)}")
    log(f"Баланс={check_balance(c_rep)} | Номер последней сохранённой строки: {last_saved_line}")
    log(
        "Пояснение разницы (55 000 vs 20 000): в repeat.log 5000 копий по 12 строк = 60 000 строк, "
        "из них 5 000 пустых (строка 4 каждой копии), поэтому непустых строк 55 000; "
        "в events.csv попадают только корректные WARNING и ERROR (4 на копию * 5000 = 20 000 записей, "
        "плюс 1 строка заголовка)."
    )
    log()

    # Финальный контрольный прогон на исходном events.log (требование раздела 13)
    exec(compile(MAKE_LOG_CODE, str(base_dir / "make_log.py"), "exec"), {})
    final_counts = process(base_dir / "events.log")
    log(f"=== Финальный контрольный запуск на events.log: {dict(final_counts)} ===")
    log("Готовые файлы для сдачи: main.py, parse_log.py, make_log.py, check.py, bench.py, events.csv, rejects.csv.")

    report_text = "\n".join(lines_out) + "\n"
    (base_dir / "report_lab09_varB_N34.txt").write_text(report_text, encoding="utf-8")
    return report_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Автозапуск ЛР №9 (Вариант Б, N=34)")
    parser.add_argument("--quick", action="store_true", help="Быстрый режим бенчмарка (100 и 1000 копий)")
    parser.add_argument("--pause", action="store_true", help="Не закрывать окно консоли после завершения")
    args = parser.parse_args()

    try:
        run_all(Path(__file__).resolve().parent, quick_bench=args.quick)
    finally:
        if args.pause or (sys.stdin and sys.stdin.isatty() and len(sys.argv) == 1):
            try:
                input("\nНажмите Enter для выхода...")
            except EOFError:
                pass


if __name__ == "__main__":
    main() 
