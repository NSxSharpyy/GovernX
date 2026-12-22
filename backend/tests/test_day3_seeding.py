"""Automated tests for GovernX Day 3 NIST matrix seeding."""

import json
from collections import Counter
from copy import deepcopy
from unittest.mock import Mock

import pytest

from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.session import create_database_engine
from app.models.models import NISTSubcategory

from scripts import seed_nist_matrix as seeder


# ==========================================================
# Test fixtures
# ==========================================================


@pytest.fixture
def valid_record():
    """Return a fresh valid NIST subcategory."""

    return {
        "code": "GV.OC-01",
        "function": "Govern",
        "category": "Organizational Context",
        "description": "Test organizational context.",
        "target_tier": 3,
    }


@pytest.fixture
def isolated_db(monkeypatch):
    """Provide an isolated database for each database test."""

    engine = create_database_engine("sqlite:///:memory:")

    Base.metadata.create_all(bind=engine)

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        factory,
    )

    try:
        yield factory
    finally:
        engine.dispose()


def write_matrix(tmp_path, records):
    """Write test records to a temporary JSON file."""

    path = tmp_path / "matrix.json"

    path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    return path


def read_rows(factory):
    """Read all records from the isolated database."""

    with factory() as db:
        return db.scalars(
            select(NISTSubcategory).order_by(
                NISTSubcategory.id
            )
        ).all()


# ==========================================================
# Valid input tests
# ==========================================================


def test_valid_record(valid_record):
    result = seeder.validate_matrix([valid_record])

    assert result == [valid_record]


def test_validation_does_not_modify_input(valid_record):
    original = deepcopy(valid_record)

    result = seeder.validate_matrix([valid_record])

    assert valid_record == original
    assert result[0] is not valid_record


@pytest.mark.parametrize("tier", [1, 2, 3, 4])
def test_valid_target_tiers(valid_record, tier):
    valid_record["target_tier"] = tier

    result = seeder.validate_matrix([valid_record])

    assert result[0]["target_tier"] == tier


# ==========================================================
# Invalid structure tests
# ==========================================================


@pytest.mark.parametrize(
    "payload",
    [None, {}, "invalid", 123, True, []],
)
def test_invalid_matrix_root(payload):
    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix(payload)


@pytest.mark.parametrize(
    "record",
    [None, 123, "invalid", [], True],
)
def test_invalid_record_type(record):
    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix([record])


@pytest.mark.parametrize(
    "field",
    [
        "code",
        "function",
        "category",
        "description",
        "target_tier",
    ],
)
def test_missing_required_field(valid_record, field):
    del valid_record[field]

    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix([valid_record])


def test_unexpected_field(valid_record):
    valid_record["unexpected"] = "invalid"

    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix([valid_record])


# ==========================================================
# Invalid field value tests
# ==========================================================


@pytest.mark.parametrize(
    "field,value",
    [
        ("code", ""),
        ("code", "INVALID"),
        ("code", "XX.OC-01"),
        ("code", "gv.oc-01"),
        ("code", "GV.OC-001"),
        ("code", "A" * 21),
        ("code", None),
        ("function", "Unknown"),
        ("function", "Protect"),
        ("function", []),
        ("function", "govern"),
        ("function", "A" * 51),
        ("category", ""),
        ("category", "   "),
        ("category", "A" * 101),
        ("category", 123),
        ("description", ""),
        ("description", "   "),
        ("description", None),
        ("description", {}),
    ],
)
def test_invalid_field_values(valid_record, field, value):
    valid_record[field] = value

    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix([valid_record])


@pytest.mark.parametrize(
    "tier",
    [-1, 0, 5, True, False, 3.0, "3", None, []],
)
def test_invalid_target_tiers(valid_record, tier):
    valid_record["target_tier"] = tier

    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix([valid_record])


def test_duplicate_subcategory_codes(valid_record):
    records = [
        valid_record,
        deepcopy(valid_record),
    ]

    with pytest.raises(seeder.MatrixValidationError):
        seeder.validate_matrix(records)


# ==========================================================
# File loading tests
# ==========================================================


def test_load_valid_matrix(tmp_path, valid_record):
    path = write_matrix(tmp_path, [valid_record])

    assert seeder.load_matrix(path) == [valid_record]


def test_missing_matrix_file(tmp_path):
    with pytest.raises(seeder.MatrixValidationError):
        seeder.load_matrix(tmp_path / "missing.json")


def test_directory_instead_of_file(tmp_path):
    with pytest.raises(seeder.MatrixValidationError):
        seeder.load_matrix(tmp_path)


@pytest.mark.parametrize(
    "content",
    [
        b'{"code":',
        b'[{"code":"A","code":"B"}]',
        b"\xff\xfe\xff",
        b'[{"target_tier":NaN}]',
        b'[{"target_tier":Infinity}]',
        b'[{"target_tier":-Infinity}]',
        b"",
    ],
)
def test_malformed_matrix_files(tmp_path, content):
    path = tmp_path / "invalid.json"

    path.write_bytes(content)

    with pytest.raises(seeder.MatrixValidationError):
        seeder.load_matrix(path)


# ==========================================================
# Actual mock matrix tests
# ==========================================================


def test_actual_mock_matrix():
    records = seeder.load_matrix()

    assert len(records) == 12

    assert len({
        record["code"] for record in records
    }) == 12


def test_actual_mock_function_coverage():
    records = seeder.load_matrix()

    counts = Counter(
        record["function"] for record in records
    )

    assert set(counts) == set(
        seeder.VALID_FUNCTIONS.values()
    )

    assert all(
        count == 2 for count in counts.values()
    )


# ==========================================================
# Database insertion tests
# ==========================================================


def test_seed_inserts_record(
    isolated_db,
    tmp_path,
    valid_record,
):
    path = write_matrix(tmp_path, [valid_record])

    result = seeder.seed_matrix(path)

    assert result == {
        "inserted": 1,
        "updated": 0,
        "total": 1,
    }

    rows = read_rows(isolated_db)

    assert len(rows) == 1

    row = rows[0]

    for field, value in valid_record.items():
        assert getattr(row, field) == value

    assert row.id is not None


def test_seed_actual_mock_matrix(isolated_db):
    result = seeder.seed_matrix()

    assert result == {
        "inserted": 12,
        "updated": 0,
        "total": 12,
    }

    rows = read_rows(isolated_db)

    assert len(rows) == 12

    expected = {
        record["code"]: record
        for record in seeder.load_matrix()
    }

    for row in rows:
        for field, value in expected[row.code].items():
            assert getattr(row, field) == value


# ==========================================================
# Idempotency and update tests
# ==========================================================


def test_seed_is_idempotent(isolated_db):
    seeder.seed_matrix()

    before = {
        row.code: row.id
        for row in read_rows(isolated_db)
    }

    result = seeder.seed_matrix()

    after = {
        row.code: row.id
        for row in read_rows(isolated_db)
    }

    assert result == {
        "inserted": 0,
        "updated": 12,
        "total": 12,
    }

    assert before == after
    assert len(after) == 12


def test_seed_updates_existing_record(
    isolated_db,
    tmp_path,
    valid_record,
):
    path = write_matrix(tmp_path, [valid_record])

    seeder.seed_matrix(path)

    original_id = read_rows(isolated_db)[0].id

    valid_record["description"] = "Updated description."
    valid_record["category"] = "Updated category"
    valid_record["target_tier"] = 4

    write_matrix(tmp_path, [valid_record])

    result = seeder.seed_matrix(path)

    assert result == {
        "inserted": 0,
        "updated": 1,
        "total": 1,
    }

    rows = read_rows(isolated_db)

    assert len(rows) == 1
    assert rows[0].id == original_id
    assert rows[0].target_tier == 4
    assert rows[0].description == "Updated description."
    assert rows[0].category == "Updated category"


def test_seed_preserves_unspecified_records(
    isolated_db,
    tmp_path,
):
    seeder.seed_matrix()

    records = seeder.load_matrix()

    path = write_matrix(
        tmp_path,
        [records[0]],
    )

    result = seeder.seed_matrix(path)

    assert result["updated"] == 1

    assert len(read_rows(isolated_db)) == 12


def test_seed_mixed_insert_and_update(
    isolated_db,
    tmp_path,
    valid_record,
):
    path = write_matrix(tmp_path, [valid_record])

    seeder.seed_matrix(path)

    existing = {
        **valid_record,
        "target_tier": 4,
    }

    new_record = {
        **valid_record,
        "code": "GV.RM-01",
        "category": "Risk Management Strategy",
    }

    write_matrix(
        tmp_path,
        [existing, new_record],
    )

    result = seeder.seed_matrix(path)

    assert result == {
        "inserted": 1,
        "updated": 1,
        "total": 2,
    }

    rows = {
        row.code: row
        for row in read_rows(isolated_db)
    }

    assert len(rows) == 2
    assert rows["GV.OC-01"].target_tier == 4
    assert "GV.RM-01" in rows


# ==========================================================
# Validation before database access
# ==========================================================


def test_invalid_input_never_opens_database(
    monkeypatch,
    tmp_path,
    valid_record,
):
    invalid = {
        **valid_record,
        "code": "INVALID",
    }

    path = write_matrix(
        tmp_path,
        [valid_record, invalid],
    )

    session_factory = Mock()

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        session_factory,
    )

    with pytest.raises(seeder.MatrixValidationError):
        seeder.seed_matrix(path)

    session_factory.assert_not_called()


def test_invalid_matrix_preserves_existing_records(
    isolated_db,
    tmp_path,
    valid_record,
):
    seeder.seed_matrix()

    before = {
        row.code: (
            row.id,
            row.description,
            row.target_tier,
        )
        for row in read_rows(isolated_db)
    }

    invalid = {
        **valid_record,
        "target_tier": 99,
    }

    path = write_matrix(
        tmp_path,
        [valid_record, invalid],
    )

    with pytest.raises(seeder.MatrixValidationError):
        seeder.seed_matrix(path)

    after = {
        row.code: (
            row.id,
            row.description,
            row.target_tier,
        )
        for row in read_rows(isolated_db)
    }

    assert before == after


# ==========================================================
# Database transaction rollback tests
# ==========================================================


def test_database_failure_rolls_back_all_inserts(
    isolated_db,
    tmp_path,
    valid_record,
):
    second = {
        **valid_record,
        "code": "GV.RM-01",
    }

    path = write_matrix(
        tmp_path,
        [valid_record, second],
    )

    engine = isolated_db.kw["bind"]

    inserted_codes = []

    def reject_second_insert(
        conn,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ):
        if statement.lstrip().upper().startswith("INSERT"):
            code = parameters[0]

            if code == "GV.RM-01":
                raise IntegrityError(
                    statement,
                    parameters,
                    Exception("Simulated database failure"),
                )

            inserted_codes.append(code)

    event.listen(
        engine,
        "before_cursor_execute",
        reject_second_insert,
    )

    try:
        with pytest.raises(IntegrityError):
            seeder.seed_matrix(path)

    finally:
        event.remove(
            engine,
            "before_cursor_execute",
            reject_second_insert,
        )

    assert inserted_codes == ["GV.OC-01"]

    with isolated_db() as db:
        count = db.scalar(
            select(func.count()).select_from(
                NISTSubcategory
            )
        )

    assert count == 0


def test_session_closed_after_success(
    isolated_db,
    monkeypatch,
    tmp_path,
    valid_record,
):
    session = isolated_db()

    close_spy = Mock(wraps=session.close)

    monkeypatch.setattr(
        session,
        "close",
        close_spy,
    )

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        lambda: session,
    )

    path = write_matrix(tmp_path, [valid_record])

    seeder.seed_matrix(path)

    close_spy.assert_called_once()


def test_session_rollback_and_close_after_failure(
    isolated_db,
    monkeypatch,
    tmp_path,
    valid_record,
):
    session = isolated_db()

    rollback_spy = Mock(wraps=session.rollback)
    close_spy = Mock(wraps=session.close)

    commit_failure = Mock(
        side_effect=IntegrityError(
            "INSERT",
            {},
            Exception("Simulated commit failure"),
        )
    )

    monkeypatch.setattr(
        session,
        "rollback",
        rollback_spy,
    )

    monkeypatch.setattr(
        session,
        "close",
        close_spy,
    )

    monkeypatch.setattr(
        session,
        "commit",
        commit_failure,
    )

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        lambda: session,
    )

    path = write_matrix(tmp_path, [valid_record])

    with pytest.raises(IntegrityError):
        seeder.seed_matrix(path)

    rollback_spy.assert_called_once()
    close_spy.assert_called_once()

    assert read_rows(isolated_db) == []


# ==========================================================
# Command-line interface tests
# ==========================================================


def test_cli_validate_only(
    monkeypatch,
    capsys,
):
    factory = Mock()

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        factory,
    )

    result = seeder.main(["--validate-only"])

    captured = capsys.readouterr()

    assert result == 0
    assert "Validation: PASS" in captured.out
    assert "Validated records: 12" in captured.out
    assert "Database writes: None" in captured.out

    factory.assert_not_called()


def test_cli_missing_file(tmp_path, capsys):
    result = seeder.main([
        str(tmp_path / "missing.json"),
        "--validate-only",
    ])

    captured = capsys.readouterr()

    assert result == 1
    assert "Matrix validation failed" in captured.err


def test_cli_successful_seeding(
    isolated_db,
    capsys,
):
    result = seeder.main([])

    captured = capsys.readouterr()

    assert result == 0
    assert "Inserted: 12" in captured.out
    assert "Result: SUCCESS" in captured.out

    assert len(read_rows(isolated_db)) == 12


def test_cli_database_failure(
    monkeypatch,
    capsys,
):
    failure = Mock(
        side_effect=IntegrityError(
            "INSERT",
            {},
            Exception("Private database error"),
        )
    )

    monkeypatch.setattr(
        seeder,
        "seed_matrix",
        failure,
    )

    result = seeder.main([])

    captured = capsys.readouterr()

    assert result == 1
    assert "Database seeding failed" in captured.err
    assert "Private database error" not in captured.err


# ==========================================================
# Day 3 additional security hardening tests
# ==========================================================


@pytest.mark.parametrize(
    "description,expected_message",
    [
        ("\ud800", "invalid Unicode"),
        ("\udfff", "invalid Unicode"),
        ("Example\x00text", "null character"),
        (
            "A" * (seeder.MAX_DESCRIPTION_LENGTH + 1),
            "exceeds",
        ),
    ],
)
def test_hardened_rejects_unsafe_description(
    valid_record,
    description,
    expected_message,
):
    candidate = deepcopy(valid_record)
    candidate["description"] = description

    with pytest.raises(
        seeder.MatrixValidationError,
        match=expected_message,
    ):
        seeder.validate_matrix([candidate])


@pytest.mark.parametrize(
    "description",
    [
        "Normal description.",
        "International text: বাংলা",
        "A" * seeder.MAX_DESCRIPTION_LENGTH,
    ],
)
def test_hardened_accepts_valid_description(
    valid_record,
    description,
):
    candidate = deepcopy(valid_record)
    candidate["description"] = description

    result = seeder.validate_matrix([candidate])

    assert result[0]["description"] == description


@pytest.mark.parametrize(
    "field",
    ["category", "description"],
)
def test_hardened_rejects_null_in_text(
    valid_record,
    field,
):
    candidate = deepcopy(valid_record)
    candidate[field] = "Example\x00text"

    with pytest.raises(
        seeder.MatrixValidationError,
        match="null character",
    ):
        seeder.validate_matrix([candidate])


def test_hardened_accepts_exact_file_size_limit(
    tmp_path,
    valid_record,
):
    path = tmp_path / "matrix.json"

    content = json.dumps([valid_record]).encode("utf-8")
    padding = seeder.MAX_MATRIX_BYTES - len(content)

    assert padding >= 0

    path.write_bytes(content + b" " * padding)

    assert path.stat().st_size == seeder.MAX_MATRIX_BYTES

    assert seeder.load_matrix(path) == [valid_record]


def test_hardened_rejects_oversized_file(
    tmp_path,
    valid_record,
):
    path = tmp_path / "matrix.json"

    content = json.dumps([valid_record]).encode("utf-8")
    padding = seeder.MAX_MATRIX_BYTES - len(content) + 1

    path.write_bytes(content + b" " * padding)

    with pytest.raises(
        seeder.MatrixValidationError,
        match="exceeds",
    ):
        seeder.load_matrix(path)


def test_hardened_rejects_excessive_json_nesting(
    tmp_path,
):
    import sys

    path = tmp_path / "matrix.json"
    depth = sys.getrecursionlimit() + 100

    path.write_text(
        "[" * depth + "0" + "]" * depth,
        encoding="utf-8",
    )

    with pytest.raises(
        seeder.MatrixValidationError,
        match="nesting",
    ):
        seeder.load_matrix(path)


def test_hardened_rejects_oversized_integer(
    tmp_path,
):
    import sys

    path = tmp_path / "matrix.json"
    original_limit = sys.get_int_max_str_digits()

    try:
        sys.set_int_max_str_digits(4300)

        path.write_text(
            "[" + "9" * 5000 + "]",
            encoding="utf-8",
        )

        with pytest.raises(
            seeder.MatrixValidationError,
            match="unsupported value",
        ):
            seeder.load_matrix(path)

    finally:
        sys.set_int_max_str_digits(original_limit)


def test_hardened_handles_file_inspection_failure(
    tmp_path,
    monkeypatch,
):
    from pathlib import Path

    path = tmp_path / "matrix.json"

    def fail_inspection(*args, **kwargs):
        raise PermissionError("PRIVATE_TEST_PATH")

    monkeypatch.setattr(
        Path,
        "is_file",
        fail_inspection,
    )

    with pytest.raises(
        seeder.MatrixValidationError,
        match="Unable to read",
    ) as error:
        seeder.load_matrix(path)

    assert "PRIVATE_TEST_PATH" not in str(error.value)


def test_hardened_handles_file_opening_failure(
    tmp_path,
    valid_record,
    monkeypatch,
):
    from pathlib import Path

    path = tmp_path / "matrix.json"

    path.write_text(
        json.dumps([valid_record]),
        encoding="utf-8",
    )

    def fail_open(*args, **kwargs):
        raise PermissionError("PRIVATE_TEST_PATH")

    monkeypatch.setattr(
        Path,
        "open",
        fail_open,
    )

    with pytest.raises(
        seeder.MatrixValidationError,
        match="Unable to read",
    ) as error:
        seeder.load_matrix(path)

    assert "PRIVATE_TEST_PATH" not in str(error.value)


@pytest.mark.parametrize(
    "description",
    [
        "\ud800",
        "\udfff",
        "Example\x00text",
        "A" * (seeder.MAX_DESCRIPTION_LENGTH + 1),
    ],
)
def test_hardened_invalid_text_never_opens_database(
    tmp_path,
    valid_record,
    description,
    monkeypatch,
):
    candidate = deepcopy(valid_record)
    candidate["description"] = description

    path = tmp_path / "matrix.json"

    path.write_text(
        json.dumps([candidate]),
        encoding="utf-8",
    )

    session_factory = Mock()

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        session_factory,
    )

    with pytest.raises(seeder.MatrixValidationError):
        seeder.seed_matrix(path)

    session_factory.assert_not_called()


def test_hardened_oversized_file_never_opens_database(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "matrix.json"

    path.write_bytes(
        b" " * (seeder.MAX_MATRIX_BYTES + 1)
    )

    session_factory = Mock()

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        session_factory,
    )

    with pytest.raises(
        seeder.MatrixValidationError,
        match="exceeds",
    ):
        seeder.seed_matrix(path)

    session_factory.assert_not_called()



def test_hardened_mixed_transaction_rollback(
    tmp_path,
    valid_record,
    isolated_db,
    monkeypatch,
):
    """Rollback both flushed inserts and updates."""

    initial_path = write_matrix(
        tmp_path,
        [valid_record],
    )

    initial_result = seeder.seed_matrix(initial_path)

    assert initial_result["inserted"] == 1

    before = read_rows(isolated_db)

    assert len(before) == 1

    original_id = before[0].id
    original_description = before[0].description
    original_tier = before[0].target_tier

    updated_record = deepcopy(valid_record)

    updated_record["description"] = (
        "Updated description that must be rolled back."
    )

    updated_record["target_tier"] = 4

    new_record = deepcopy(valid_record)

    new_record["code"] = "GV.RM-01"
    new_record["category"] = "Risk Management Strategy"
    new_record["description"] = (
        "New record that must be rolled back."
    )

    mixed_path = write_matrix(
        tmp_path,
        [updated_record, new_record],
    )

    session = isolated_db()

    rollback_spy = Mock(wraps=session.rollback)
    close_spy = Mock(wraps=session.close)

    monkeypatch.setattr(
        session,
        "rollback",
        rollback_spy,
    )

    monkeypatch.setattr(
        session,
        "close",
        close_spy,
    )

    flushed_state = {}

    def fail_after_flush():
        session.flush()

        rows = session.scalars(
            select(NISTSubcategory)
        ).all()

        flushed_state.update(
            {
                row.code: (
                    row.description,
                    row.target_tier,
                )
                for row in rows
            }
        )

        assert len(flushed_state) == 2

        assert flushed_state[valid_record["code"]] == (
            updated_record["description"],
            updated_record["target_tier"],
        )

        assert new_record["code"] in flushed_state

        raise IntegrityError(
            "Simulated commit failure",
            None,
            RuntimeError("PRIVATE_TEST_ERROR"),
        )

    monkeypatch.setattr(
        session,
        "commit",
        fail_after_flush,
    )

    monkeypatch.setattr(
        seeder,
        "SessionLocal",
        lambda: session,
    )

    with pytest.raises(IntegrityError):
        seeder.seed_matrix(mixed_path)

    assert len(flushed_state) == 2

    rollback_spy.assert_called_once()
    close_spy.assert_called_once()

    after = read_rows(isolated_db)

    assert len(after) == 1

    assert after[0].id == original_id
    assert after[0].code == valid_record["code"]
    assert after[0].description == original_description
    assert after[0].target_tier == original_tier

    assert all(
        row.code != new_record["code"]
        for row in after
    )
