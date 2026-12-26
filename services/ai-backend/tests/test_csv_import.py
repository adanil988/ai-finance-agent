"""Tests for two-phase safe CSV importer and formula-injection protection (FAZ 12)."""

from datetime import date

import pytest

from app.finance.csv_importer import (
    ColumnMapping,
    build_commit_transactions,
    decode_csv_bytes,
    parse_csv_date,
    parse_turkish_money_to_minor,
    preview_csv_import,
    sanitize_csv_cell,
)


def test_turkish_money_and_date_parsers_use_zero_float() -> None:
    assert parse_turkish_money_to_minor("1.250,50 TL") == (125_050, False)
    assert parse_turkish_money_to_minor("-450,00") == (45_000, True)
    assert parse_turkish_money_to_minor("52.000") == (5_200_000, False)
    assert parse_turkish_money_to_minor("1,250.75 USD") == (125_075, False)
    assert parse_csv_date("2026-12-01") == date(2026, 12, 1)
    assert parse_csv_date("01.12.2026") == date(2026, 12, 1)
    assert parse_csv_date("01/12/2026") == date(2026, 12, 1)


def test_csv_formula_injection_is_neutralized() -> None:
    for payload in ("=CMD|' /C calc'!A0", "+SUM(A1:A2)", "@HYPERLINK('http://x')", "-1+1"):
        cleaned, flagged = sanitize_csv_cell(payload)
        assert flagged is True
        assert cleaned.startswith("'")


def test_csv_preview_duplicate_detection_and_confirmed_commit() -> None:
    csv_text = (
        "Tarih;Açıklama;Tutar;Para Birimi;Tür\n"
        "01.12.2026;Maaş ödemesi;52.000,00;TRY;income\n"
        "05.12.2026;Migros market;-1.250,50;TRY;expense\n"
        "05.12.2026;Migros market;-1.250,50;TRY;expense\n"
        "06.12.2026;=HYPERLINK('http://evil');-100,00;TRY;expense\n"
        "bozuk-tarih;Hatalı satır;100,00;TRY;expense\n"
    )
    mapping = ColumnMapping(
        date_column="Tarih",
        description_column="Açıklama",
        amount_column="Tutar",
        currency_column="Para Birimi",
        type_column="Tür",
    )
    preview = preview_csv_import(csv_text, filename="ekstre.csv", mapping=mapping)
    assert preview.total_rows == 5
    assert preview.valid_count == 3
    assert preview.duplicate_count == 1
    assert preview.error_count == 1
    assert preview.formula_warning_count == 1
    assert preview.rows[3].description.startswith("'")

    with pytest.raises(ValueError, match="Kullanıcı onayı"):
        build_commit_transactions(preview, confirmed=False)

    committed = build_commit_transactions(preview, confirmed=True)
    assert len(committed) == 3
    assert committed[0]["amount_minor"] == 5_200_000
    assert committed[1]["amount_minor"] == 125_050
    assert committed[2]["source"] == "csv_import"


def test_decode_csv_bytes_enforces_size_limit() -> None:
    with pytest.raises(ValueError, match="sınırını aşıyor"):
        decode_csv_bytes(b"a" * (4 * 1024 * 1024 + 1))
