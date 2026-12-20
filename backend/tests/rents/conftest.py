"""Builds made-up rows in the shape of the official Rent Contracts file."""

import csv
import gzip
from pathlib import Path

import pytest

DEFAULT_ROW = {
    "contract_id": "CRT1",
    "contract_reg_type_id": "1",
    "contract_reg_type_ar": "جديد",
    "contract_reg_type_en": "New",
    "contract_start_date": "2026-06-01",
    "contract_end_date": "2027-05-31",
    "contract_amount": "120000",
    "annual_amount": "120000",
    "no_of_prop": "1",
    "line_number": "1",
    "is_free_hold": "1",
    "ejari_bus_property_type_id": "2",
    "ejari_bus_property_type_ar": "وحدة",
    "ejari_bus_property_type_en": "Unit",
    "ejari_property_type_id": "842",
    "ejari_property_type_en": "Flat",
    "ejari_property_type_ar": "شقه",
    "ejari_property_sub_type_id": "2",
    "ejari_property_sub_type_en": "2 bed rooms+hall",
    "ejari_property_sub_type_ar": "غرفتين و صالة",
    "property_usage_en": "Residential",
    "property_usage_ar": "سكني",
    "project_number": "1",
    "project_name_ar": "برج تجريبي",
    "project_name_en": "Example Tower",
    "master_project_ar": "دبي مارينا",
    "master_project_en": "Dubai Marina",
    "area_id": "330",
    "area_name_ar": "مرسى دبي",
    "area_name_en": "Marsa Dubai",
    "actual_area": "95.5",
    "nearest_landmark_ar": "",
    "nearest_landmark_en": "",
    "nearest_metro_ar": "",
    "nearest_metro_en": "",
    "nearest_mall_ar": "",
    "nearest_mall_en": "",
    "tenant_type_id": "1",
    "tenant_type_ar": "شخص",
    "tenant_type_en": "Person",
    "load_timestamp": "2026-12-19T15:57:31.000Z",
}


def write_csv(path: Path, rows: list[dict], *, without: tuple[str, ...] = ()) -> Path:
    """Write rows to `path`. Each row overrides the defaults; `without` omits columns."""
    columns = [name for name in DEFAULT_ROW if name not in without]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(DEFAULT_ROW | row for row in rows)
    return path


@pytest.fixture
def make_csv():
    return write_csv
