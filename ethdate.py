import datetime
MONTHS = ["መስከረም","ጥቅምት","ኅዳር","ታኅሣሥ","ጥር","የካቲት","መጋቢት","ሚያዝያ","ግንቦት","ሰኔ","ሐምሌ","ነሐሴ","ጳጉሜን"]
DAYS = ["ሰኞ","ማክሰኞ","ረቡዕ","ሐሙስ","ዓርብ","ቅዳሜ","እሑድ"]
def to_eth(d: datetime.date):
    jdn = d.toordinal() + 1721425
    era = 1723856
    r = (jdn - era) % 1461
    n = r % 365 + 365 * (r // 1460)
    y = 4 * ((jdn - era) // 1461) + r // 365 - r // 1460
    return y, n // 30 + 1, n % 30 + 1
def labels(d: datetime.date):
    y, m, dd = to_eth(d)
    short = f"{MONTHS[m-1]} {dd}, {y}"
    return dict(date_short=short, date_long=f"{DAYS[d.weekday()]} · {short} ዓ.ም")
if __name__ == "__main__":
    print(to_eth(datetime.date(2026, 12, 7)), labels(datetime.date(2026, 12, 15)))
