
import csv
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
            line = raw.rstrip("\r\n")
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
