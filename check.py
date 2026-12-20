
import csv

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
