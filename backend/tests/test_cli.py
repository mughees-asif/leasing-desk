import json

import pytest

from leasing_desk.claude import ClaudeError
from leasing_desk.cli import main


def test_import_then_report(tmp_path, capsys, make_csv):
    source = make_csv(tmp_path / "rents.csv", [{}, {"contract_id": "X", "no_of_prop": "2"}])
    store, page = tmp_path / "data" / "rents.parquet", tmp_path / "docs" / "rents.md"

    assert main(["rents", "import", str(source), "--out", str(store), "--since", "2025-01-01"]) == 0
    assert "Kept 1 of 2 rows" in capsys.readouterr().out
    saved = json.loads((tmp_path / "data" / "rents.import.json").read_text())
    assert saved["dropped"] == {"several_properties": 1}

    assert main(["rents", "report", "--store", str(store), "--out", str(page)]) == 1
    assert "**Result: Fail**" in page.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "argv",
    [
        ["rents", "import", "missing.csv", "--out", "x.parquet", "--since", "2025-01-01"],
        ["rents", "report", "--store", "missing.parquet", "--out", "x.md"],
    ],
)
def test_missing_file_gives_one_line_error_and_exit_2(argv, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(argv) == 2
    error = capsys.readouterr().err
    assert "missing." in error
    assert error.count("\n") == 1


def test_wrong_file_gives_one_line_error_and_exit_2(tmp_path, capsys):
    source = tmp_path / "other.csv"
    source.write_text("a,b\n1,2\n")
    out = tmp_path / "x.parquet"
    assert main(["rents", "import", str(source), "--out", str(out), "--since", "2025-01-01"]) == 2
    assert "other.csv is missing: contract_id" in capsys.readouterr().err


def test_unreadable_inputs_give_one_line_error_and_exit_2(tmp_path, capsys, make_csv):
    out = tmp_path / "x.parquet"
    command = ["rents", "import", str(tmp_path), "--out", str(out), "--since", "2025-01-01"]
    assert main(command) == 2  # a folder, not a file
    source = make_csv(tmp_path / "rents.csv", [{}])
    assert main([*command[:2], str(source), *command[3:]]) == 0
    capsys.readouterr()
    out.write_bytes(b"damaged")
    assert main(["rents", "report", "--store", str(out), "--out", str(tmp_path / "x.md")]) == 2
    assert capsys.readouterr().err.count("\n") == 1


@pytest.mark.parametrize(
    "parts,warning",
    [
        (["0001"], "Only part 1 was given"),
        (["0001", "0003", "0004"], "Missing part 2"),
        (["0002", "0005"], "Missing parts 1, 3, 4"),
        (["0001", "0002"], None),
        ([""], None),
    ],
)
def test_import_warns_when_parts_look_missing(tmp_path, capsys, make_csv, parts, warning):
    """Each part is a mix of every year, so a partial import looks healthy but undercounts."""
    sources = [
        make_csv(
            tmp_path / f"rents_2026-12-18_{part}.csv".replace("_.", "."),
            [{"contract_id": f"C{part}"}],
        )
        for part in parts
    ]
    command = ["rents", "import", *map(str, sources), "--out", str(tmp_path / "x.parquet")]
    assert main([*command, "--since", "2025-01-01"]) == 0
    captured = capsys.readouterr()
    assert f"from {len(parts)} file" in captured.out
    assert (warning in captured.err) if warning else captured.err == ""


def app_mode(env):
    from fastapi.testclient import TestClient

    from leasing_desk.cli import demo_app

    http = TestClient(demo_app(None, env))
    sample = http.get("/api/samples").json()[0]
    return http.post("/api/enquiries", json={"text": sample["text"]})


@pytest.mark.parametrize("env", [{}, {"ANTHROPIC_API_KEY": " "}])
def test_server_runs_on_samples_without_a_key(env):
    response = app_mode(env)
    assert (response.status_code, response.json()["mode"]) == (200, "sample")


def test_server_calls_claude_when_there_is_a_key(monkeypatch):
    used = {}

    class FakeLive:
        def __init__(self, client, *, read_model, write_model):
            used.update(read=read_model, write=write_model, timeout=client.timeout)
            used["retries"] = client.max_retries

        def ask(self, **_):
            raise ClaudeError("unavailable")

    monkeypatch.setattr("leasing_desk.cli.LiveClaude", FakeLive)
    assert app_mode({"ANTHROPIC_API_KEY": "k", "WRITE_MODEL": "other"}).status_code == 503
    assert used == {"read": "claude-haiku-5-5", "write": "other", "timeout": 30, "retries": 1}
