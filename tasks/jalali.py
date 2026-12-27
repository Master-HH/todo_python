"""Small, dependency-free Jalali/Gregorian conversion helpers for validation and tests."""

from datetime import date


def jalali_to_gregorian(year: int, month: int, day: int) -> date:
    """Convert a valid Jalali date to ``datetime.date`` using integer arithmetic."""
    if not all(isinstance(value, int) for value in (year, month, day)):
        raise ValueError("Jalali date parts must be integers")
    if year < 1 or not 1 <= month <= 12 or day < 1:
        raise ValueError("Invalid Jalali date")

    jy = year + 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4)
    days += day + ((month - 1) * 31 if month < 7 else ((month - 7) * 30) + 186)
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        gy += 100 * ((days - 1) // 36524)
        days = (days - 1) % 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gregorian = date(gy, 1, 1).fromordinal(date(gy, 1, 1).toordinal() + days)
    if gregorian_to_jalali(gregorian) != (year, month, day):
        raise ValueError("Invalid Jalali date")
    return gregorian


def gregorian_to_jalali(value: date) -> tuple[int, int, int]:
    """Convert a Gregorian ``date`` to a Jalali ``(year, month, day)`` tuple."""
    if not isinstance(value, date):
        raise ValueError("A Gregorian date is required")

    gy = value.year - 1600
    gm = value.month - 1
    gd = value.day - 1
    day_count = 365 * gy + ((gy + 3) // 4) - ((gy + 99) // 100) + ((gy + 399) // 400)
    month_days = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    day_count += sum(month_days[:gm])
    if gm > 1 and ((gy + 1600) % 4 == 0 and ((gy + 1600) % 100 != 0 or (gy + 1600) % 400 == 0)):
        day_count += 1
    day_count += gd
    j_day_no = day_count - 79
    cycle = j_day_no // 12053
    j_day_no %= 12053
    jy = 979 + (33 * cycle) + (4 * (j_day_no // 1461))
    j_day_no %= 1461
    if j_day_no >= 366:
        jy += (j_day_no - 1) // 365
        j_day_no = (j_day_no - 1) % 365
    if j_day_no < 186:
        return jy, 1 + (j_day_no // 31), 1 + (j_day_no % 31)
    return jy, 7 + ((j_day_no - 186) // 30), 1 + ((j_day_no - 186) % 30)
