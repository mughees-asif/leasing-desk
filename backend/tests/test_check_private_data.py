import pytest

from check_private_data import find_phone_numbers, main

# Joined so that this file passes its own check.
MOBILE = "50" + "1234567"
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


@pytest.mark.parametrize(
    "text",
    [
        "+971" + MOBILE,
        "00971" + MOBILE,
        "0" + MOBILE,
        "+971 50 " + "123 4567",
        "050-" + "123-4567",
        "+971 (0)50 " + "123 4567",
        "wa.me/971" + MOBILE,
        "050." + "123.4567",
        "(050) " + "123 4567",
        "050 - " + "1234567",
        "050  " + "123  4567",
        "050\N{NON-BREAKING HYPHEN}" + "123\N{NON-BREAKING HYPHEN}4567",
        ("0" + MOBILE).translate(ARABIC_DIGITS),
    ],
)
def test_finds_uae_mobile_numbers(text):
    assert len(find_phone_numbers(f"call {text} now")) == 1


@pytest.mark.parametrize(
    "text", ["AED 130,000", "contract 20501234567890", "2026-12-20", "0.0501234567", "0.501234567"]
)
def test_ignores_other_numbers(text):
    assert find_phone_numbers(text) == []


def test_main_reports_file_and_line_but_not_the_number(tmp_path, capsys):
    file = tmp_path / "a.md"
    file.write_text("ok\n0" + MOBILE + "\n")
    assert main([str(file)]) == 1
    out = capsys.readouterr().out
    assert "a.md:2" in out
    assert MOBILE not in out


def test_main_passes_clean_and_binary_files(tmp_path):
    clean, binary = tmp_path / "a.md", tmp_path / "b.png"
    clean.write_text("AED 130,000")
    binary.write_bytes(b"\xff\xfe\x00")
    assert main([str(clean), str(binary)]) == 0
