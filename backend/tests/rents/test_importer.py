from datetime import date

import duckdb
import pytest

from leasing_desk.rents.importer import SourceFormatError, import_rents

SINCE = date(2025, 1, 1)


def rows_in(store):
    return duckdb.read_parquet(str(store)).fetchall()


@pytest.fixture
def run(tmp_path, make_csv):
    """Import made-up rows and return the report and the stored rows."""

    def _run(rows):
        out = tmp_path / "rents.parquet"
        report = import_rents([make_csv(tmp_path / "rents.csv", rows)], out, since=SINCE)
        return report, rows_in(out)

    return _run


def test_keeps_a_normal_contract(run):
    report, stored = run([{}])
    assert report.rows_read == 1
    assert report.rows_kept == 1
    assert report.dropped == {}
    assert report.newest_start == date(2026, 6, 1)
    assert report.loaded_on == date(2026, 12, 19)
    assert stored == [
        (
            "CRT1-1",
            date(2026, 6, 1),
            120000.0,
            2,
            "flat",
            95.5,
            "Example Tower",
            "Dubai Marina",
            "Marsa Dubai",
            date(2026, 12, 19),
        )
    ]


@pytest.mark.parametrize(
    "reason,row",
    [
        ("no_record_id", {"contract_id": " "}),
        ("no_record_id", {"line_number": ""}),
        ("not_residential", {"property_usage_en": "Commercial"}),
        ("not_flat_or_villa", {"ejari_property_type_id": "99999999999999999999"}),
        ("not_flat_or_villa", {"ejari_property_type_id": "inf"}),
        ("not_flat_or_villa", {"ejari_property_type_id": "4"}),  # labour camp
        ("renewal", {"contract_reg_type_id": "2"}),
        ("several_properties", {"no_of_prop": "3"}),
        ("bedrooms_unknown", {"ejari_property_sub_type_id": "621"}),  # penthouse
        ("bedrooms_unknown", {"ejari_property_sub_type_id": ""}),
        ("not_about_a_year", {"contract_end_date": "2026-06-30"}),
        ("not_about_a_year", {"contract_end_date": "not a date"}),
        ("amount_out_of_range", {"annual_amount": "1"}),
        ("amount_out_of_range", {"annual_amount": "900000000"}),
        ("amount_out_of_range", {"annual_amount": ""}),
        ("too_old", {"contract_start_date": "2024-12-31", "contract_end_date": "2025-12-30"}),
    ],
)
def test_drops_with_reason(run, reason, row):
    report, stored = run([{"contract_id": "GOOD"}, row])
    assert report.dropped == {reason: 1}
    assert [kept[0] for kept in stored] == ["GOOD-1"]


def test_keeps_only_the_first_of_a_repeated_record(run):
    report, stored = run([{"annual_amount": "100000"}, {"annual_amount": "200000"}])
    assert report.dropped == {"duplicate": 1}
    assert [row[2] for row in stored] == [100000.0]


def test_first_matching_reason_wins_and_counts_add_up(run):
    report, _ = run(
        [
            {},
            {"contract_id": "CRT2", "property_usage_en": "Commercial", "no_of_prop": "9"},
            {"contract_id": "CRT3", "contract_reg_type_id": "2"},
            {"contract_id": "CRT4", "contract_reg_type_id": "2"},
            {},
        ]
    )
    assert report.dropped == {"not_residential": 1, "renewal": 2, "duplicate": 1}
    assert report.rows_read == report.rows_kept + sum(report.dropped.values()) == 5


def test_villas_and_studios(run):
    _, stored = run(
        [
            {
                "contract_id": "V",
                "ejari_property_type_id": "841",
                "ejari_property_sub_type_id": "4",
            },
            {"contract_id": "S1", "ejari_property_sub_type_id": "11"},
            {
                "contract_id": "S2",
                "ejari_property_type_id": "903",
                "ejari_property_sub_type_id": "",
            },
        ]
    )
    assert {row[0]: (row[3], row[4]) for row in stored} == {
        "V-1": (4, "villa"),
        "S1-1": (0, "flat"),
        "S2-1": (0, "flat"),
    }


def test_codes_written_as_decimals_still_match(run):
    report, _ = run([{"ejari_property_type_id": "842.00", "ejari_property_sub_type_id": "2.00"}])
    assert report.rows_kept == 1


def test_day_first_dates_are_read(run):
    _, stored = run([{"contract_start_date": "02-06-2026", "contract_end_date": "01-06-2027"}])
    assert stored[0][1] == date(2026, 6, 2)


def test_reads_split_gzip_parts_with_arabic_and_quoted_commas(tmp_path, make_csv):
    parts = [
        make_csv(tmp_path / "p_0001.csv.gz", [{"project_name_en": "Tower A, Phase 1"}]),
        make_csv(tmp_path / "p_0002.csv.gz", [{"contract_id": "CRT2", "project_name_en": "برج"}]),
    ]
    out = tmp_path / "rents.parquet"
    assert import_rents(parts, out, since=SINCE).rows_kept == 2
    assert {row[6] for row in rows_in(out)} == {"Tower A, Phase 1", "برج"}


def test_missing_column_names_it_and_keeps_previous_output(tmp_path, make_csv):
    good = make_csv(tmp_path / "p_0001.csv", [{}])
    bad = make_csv(tmp_path / "p_0002.csv", [{}], without=("annual_amount",))
    out = tmp_path / "rents.parquet"
    out.write_bytes(b"previous")
    with pytest.raises(SourceFormatError, match=r"p_0002\.csv.*annual_amount"):
        import_rents([good, bad], out, since=SINCE)
    assert out.read_bytes() == b"previous"


@pytest.mark.parametrize(
    "bad_line",
    [b"only,three,fields\r\n", b"CRT9" + b",x" * 60 + b"\r\n", b"\xff\xfe" + b"," * 40 + b"\r\n"],
)
def test_malformed_line_is_counted_not_fatal(tmp_path, make_csv, bad_line):
    source = make_csv(tmp_path / "rents.csv", [{}, {"contract_id": "CRT2"}])
    with source.open("ab") as file:
        file.write(bad_line)
    report = import_rents([source], tmp_path / "rents.parquet", since=SINCE)
    assert report.rows_kept == 2
    assert report.dropped == {"unreadable": 1}
    assert report.rows_read == 3


def test_parts_may_order_columns_differently(tmp_path, make_csv):
    first = make_csv(tmp_path / "p_0001.csv", [{}])
    second = tmp_path / "p_0002.csv"
    with make_csv(tmp_path / "p.csv", [{"contract_id": "CRT2"}]).open(encoding="utf-8") as file:
        second.write_text("".join(",".join(reversed(x.strip().split(","))) + "\n" for x in file))
    out = tmp_path / "rents.parquet"
    import_rents([first, second], out, since=SINCE)
    one, two = rows_in(out)
    assert one[1:] == two[1:]


def test_future_start_is_not_newest(run):
    report, _ = run(
        [
            {},
            {
                "contract_id": "X",
                "contract_start_date": "2205-01-01",
                "contract_end_date": "2205-12-31",
            },
        ]
    )
    assert report.newest_start == date(2026, 6, 1)


@pytest.mark.parametrize("size", ["0", "", "-5"])
def test_unknown_size_becomes_null(run, size):
    _, stored = run([{"actual_area": size}])
    assert stored[0][5] is None


def test_names_are_trimmed_and_empty_names_are_null(run):
    _, stored = run([{"project_name_en": "  Example Tower ", "master_project_en": " "}])
    assert stored[0][6:8] == ("Example Tower", None)


def test_leaves_no_temporary_files(tmp_path, make_csv):
    import_rents([make_csv(tmp_path / "r.csv", [{}])], tmp_path / "rents.parquet", since=SINCE)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["r.csv", "rents.parquet"]


def test_contract_with_several_lines_is_dropped_even_if_it_claims_one_home(run):
    """The yearly amount is for the whole contract, so each line would overstate the rent."""
    lines = [{"contract_id": "MANY", "line_number": str(i)} for i in range(1, 4)]
    report, stored = run([{}, *lines])
    assert report.dropped == {"several_properties": 3}
    assert len(stored) == 1


def test_overlapping_downloads_keep_the_newer_row(tmp_path, make_csv):
    june = {"annual_amount": "100000", "load_timestamp": "2026-06-01T10:00:00.000Z"}
    december = {"annual_amount": "130000", "load_timestamp": "2026-12-01T10:00:00.000Z"}
    sources = [make_csv(tmp_path / "a.csv", [june]), make_csv(tmp_path / "b.csv", [december])]
    out = tmp_path / "rents.parquet"
    assert import_rents(sources, out, since=SINCE).dropped == {"duplicate": 1}
    assert rows_in(out)[0][2] == 130000.0


def refuses(tmp_path, source, message):
    """The import stops with `message` and leaves the previous output alone."""
    out = tmp_path / "rents.parquet"
    out.write_bytes(b"previous")
    with pytest.raises(SourceFormatError, match=message):
        import_rents([source], out, since=SINCE)
    assert out.read_bytes() == b"previous"


def test_unclosed_quote_that_swallows_rows_stops_the_import(tmp_path, make_csv):
    rows = [{"contract_id": f"C{i}"} for i in range(1_000)]
    source = make_csv(tmp_path / "rents.csv", rows)
    text = source.read_text(encoding="utf-8").replace("Example Tower", '"Example Tower', 1)
    source.write_text(text, encoding="utf-8", newline="")
    refuses(tmp_path, source, "lines could not be matched to rows")


def test_line_break_inside_a_quoted_name_is_reported_not_fatal(run):
    report, _ = run([{"project_name_en": "Tower\nA"}, {"contract_id": "CRT2"}])
    assert report.rows_kept == 2
    assert report.unmatched_lines == 1


def test_nothing_usable_stops_the_import_and_says_why(tmp_path, make_csv):
    rows = [{"contract_id": f"C{i}", "contract_start_date": "2026/06/01"} for i in range(3)]
    refuses(tmp_path, make_csv(tmp_path / "a.csv", rows), "No usable.*not_about_a_year: 3")
    refuses(tmp_path, make_csv(tmp_path / "b.csv", []), "No usable")


def test_unreadable_publish_date_stops_the_import(tmp_path, make_csv):
    source = make_csv(tmp_path / "a.csv", [{"load_timestamp": "sometime"}])
    refuses(tmp_path, source, "load_timestamp")


def test_interrupted_download_stops_the_import(tmp_path, make_csv):
    source = make_csv(tmp_path / "a.csv.gz", [{"contract_id": f"C{i}"} for i in range(5_000)])
    source.write_bytes(source.read_bytes()[:-2_000])
    refuses(tmp_path, source, r"a\.csv\.gz is incomplete or damaged")
