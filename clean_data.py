# -*- coding: utf-8 -*-
"""
تنظيف ودمج ملفات متعددة في ملف واحد.

يقرأ ملفات CSV الخام (أسماء أعمدة مختلفة، صيغ تواريخ مختلفة، وحدات مختلفة)
ويخرج: clean_data.csv + quality_report.json

التشغيل:
    pip install pandas
    python clean_data.py
"""
import json
import re
import pandas as pd

FILES = ["raw_data_a.csv", "raw_data_b.csv", "raw_data_c.csv"]

# كل اسم عمود في الملفات الخام ومقابله الاسم الموحد
COLUMN_ALIASES = {
    "date": ["التاريخ", "date"],
    "site": ["الموقع", "location"],
    "variety": ["الصنف", "variety"],
    "received": ["الكمية المستلمة", "received_ton"],
    "packed": ["الكمية المعبأة", "packed_ton"],
    "rejected": ["المرفوض", "rejected_kg"],
    "notes": ["ملاحظات"],
}

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"]

stats = {
    "rows_read": 0,
    "duplicates_removed": 0,
    "dates_fixed": 0,
    "unit_conversions": 0,
    "text_trimmed": 0,
    "missing_values": 0,
    "files_merged": len(FILES),
}


def to_number(value):
    """يحول '1,240' أو ' 990 ' إلى رقم، ويرجع None لو القيمة ناقصة أو '-'. """
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if text in ("", "-", "—", "nan"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_date(value):
    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(text, format=fmt), fmt
        except ValueError:
            continue
    return pd.NaT, None


frames = []
for path in FILES:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    raw.columns = [c.strip() for c in raw.columns]

    # مطابقة أسماء الأعمدة بعد إزالة المسافات
    mapping = {}
    for standard, aliases in COLUMN_ALIASES.items():
        for column in raw.columns:
            if column in aliases:
                mapping[column] = standard
    frame = raw.rename(columns=mapping)

    is_ton = any(c.endswith("ton") for c in mapping)
    stats["rows_read"] += len(frame)

    parsed = []
    for value in frame["date"]:
        moment, fmt = parse_date(value)
        if fmt and fmt != "%Y-%m-%d":
            stats["dates_fixed"] += 1
        parsed.append(moment)
    frame["date"] = parsed

    for column in ("site", "variety", "notes"):
        if column in frame:
            original = frame[column].astype(str)
            cleaned = original.str.strip()
            stats["text_trimmed"] += int(((cleaned != original) & (cleaned != "")).sum())
            frame[column] = cleaned
    frame["notes"] = frame.get("notes", "").replace("", "بدون ملاحظة")

    for column in ("received", "packed", "rejected"):
        values = frame[column].map(to_number) if column in frame else None
        if values is None:
            frame[column] = None
            continue
        stats["missing_values"] += int(values.isna().sum())
        if is_ton and column in ("received", "packed"):
            values = values * 1000
            stats["unit_conversions"] += int(values.notna().sum())
        frame[column] = values

    frames.append(frame[["date", "site", "variety", "received", "packed", "rejected", "notes"]])

frames = [frame.dropna(axis=1, how="all") for frame in frames]
data = pd.concat(frames, ignore_index=True)

before = len(data)
data = data.drop_duplicates(subset=["date", "site", "variety", "received", "packed", "rejected"])
stats["duplicates_removed"] = before - len(data)

data = data.sort_values(["date", "site", "variety"])
data["date"] = data["date"].dt.strftime("%Y-%m-%d")
data.columns = ["التاريخ", "الموقع", "الصنف", "المستلم_كجم", "المعبأ_كجم", "المرفوض_كجم", "ملاحظات"]
data.to_csv("clean_data.csv", index=False, encoding="utf-8")

stats["rows_out"] = len(data)
stats["dates_out_of_range"] = int((pd.to_datetime(data["التاريخ"]).dt.year != 2026).sum())

with open("quality_report.json", "w", encoding="utf-8") as handle:
    json.dump(stats, handle, ensure_ascii=False, indent=2)

print("تم التنظيف")
print(f"صفوف مقروءة: {stats['rows_read']}")
print(f"صفوف بعد التنظيف: {stats['rows_out']}")
print(f"تكرارات محذوفة: {stats['duplicates_removed']}")
print(f"تواريخ مصححة: {stats['dates_fixed']}")
print(f"تحويل وحدات (طن إلى كجم): {stats['unit_conversions']}")
print(f"قيم ناقصة معلّمة: {stats['missing_values']}")
print("الملف الناتج: clean_data.csv")
