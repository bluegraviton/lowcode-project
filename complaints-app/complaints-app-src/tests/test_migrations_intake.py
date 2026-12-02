"""Migration 0002: complaints, milestones, correspondence, public holidays (S2b).

Stage-specific: SQLite. Run again unchanged on PostgreSQL at M1.
"""

from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, insert, inspect, text
from sqlalchemy.exc import IntegrityError

from app import create_app  # noqa: F401  (importing the app registers every model)
from app.config import ENV_DATABASE_URL
from app.core.audit.models import AuditEvent
from app.core.holidays.models import PublicHoliday
from app.features.complaints.models import Complaint
from app.features.correspondence.models import Correspondence
from app.features.milestones.models import Milestone

ROOT = Path(__file__).resolve().parent.parent
NEW_TABLES = {"complaints", "milestones", "correspondence", "public_holidays"}
UTC_NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


def alembic_config(url, monkeypatch):
    monkeypatch.setenv(ENV_DATABASE_URL, url)
    config = AlembicConfig(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


@pytest.fixture
def migrated(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    config = alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    return create_engine(url), config, url


def user_row(connection, email="h@example.com"):
    result = connection.execute(
        text(
            "INSERT INTO users (name, email, password_hash, role, active, created_at) "
            "VALUES ('H', :e, 'x', 'handler', 1, '2026-11-20 12:00:00')"
        ),
        {"e": email},
    )
    return result.lastrowid


def complaint_values(handler_id, **overrides):
    values = dict(
        reference="CMP-2026-0001",
        handler_id=handler_id,
        complainant_name="N",
        complainant_email="n@example.com",
        received_date=date(2026, 11, 2),
        received_channel="email",
        product="home",
        category="claims_handling",
        description="d",
        status="logged",
        revision=1,
        created_at=UTC_NOW,
        updated_at=UTC_NOW,
    )
    values.update(overrides)
    return values


def test_there_is_one_head_and_it_is_0002(migrated):
    _, config, _ = migrated
    assert ScriptDirectory.from_config(config).get_heads() == ["0002"]


def test_upgrade_head_creates_the_new_tables(migrated):
    engine, _, _ = migrated
    assert set(inspect(engine).get_table_names()) >= NEW_TABLES


def test_downgrade_to_0001_removes_the_new_tables_and_the_audit_key(migrated):
    engine, config, _ = migrated
    command.downgrade(config, "0001")
    inspector = inspect(create_engine(str(engine.url)))
    assert not NEW_TABLES & set(inspector.get_table_names())
    assert {"users", "audit_events"} <= set(inspector.get_table_names())
    referred = {fk["referred_table"] for fk in inspector.get_foreign_keys("audit_events")}
    assert referred == {"users"}


def test_downgrade_then_upgrade_again_works(migrated):
    engine, config, _ = migrated
    command.downgrade(config, "0001")
    command.upgrade(config, "head")
    assert set(inspect(create_engine(str(engine.url))).get_table_names()) >= NEW_TABLES


def test_downgrade_to_base_leaves_only_the_version_table(migrated):
    engine, config, _ = migrated
    command.downgrade(config, "base")
    assert set(inspect(create_engine(str(engine.url))).get_table_names()) == {"alembic_version"}


def test_a_database_at_0001_with_a_user_upgrades_without_losing_it(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    config = alembic_config(url, monkeypatch)
    command.upgrade(config, "0001")
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id = user_row(connection)
        connection.execute(
            AuditEvent.__table__.insert().values(
                action="user_provisioned",
                actor_id=None,
                complaint_id=None,
                change_details={"user_id": user_id, "role": "handler"},
                created_at=UTC_NOW,
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM users")).scalar() == 1
        assert connection.execute(text("SELECT count(*) FROM audit_events")).scalar() == 1


def test_audit_events_complaint_id_is_a_foreign_key(migrated):  # SC-06 groundwork
    engine, _, _ = migrated
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                AuditEvent.__table__.insert().values(
                    action="complaint_created",
                    actor_id=None,
                    complaint_id=999,
                    change_details={"reference": "CMP-2026-0001"},
                    created_at=UTC_NOW,
                )
            )


def test_audit_events_may_still_have_no_complaint(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        connection.execute(
            AuditEvent.__table__.insert().values(
                action="login_failed",
                actor_id=None,
                complaint_id=None,
                change_details={},
                created_at=UTC_NOW,
            )
        )


def test_reference_is_unique_and_handler_is_required(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        handler = user_row(connection)
        connection.execute(insert(Complaint.__table__).values(complaint_values(handler)))
        with pytest.raises(IntegrityError):
            connection.execute(insert(Complaint.__table__).values(complaint_values(handler)))
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Complaint.__table__).values(
                    complaint_values(None, reference="CMP-2026-0002")
                )
            )


def test_complaint_handler_must_exist(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(insert(Complaint.__table__).values(complaint_values(999)))


@pytest.mark.parametrize(
    "field, bad",
    [
        ("status", "reopened"),
        ("received_channel", "carrier_pigeon"),
        ("product", "boat"),
        ("category", "other"),
        ("outcome", "maybe"),
        ("root_cause_category", "bad_luck"),
        ("day40_outcome", "late"),
        ("redress_amount", -1),
    ],
)
def test_complaint_check_constraints_reject_invalid_values(migrated, field, bad):
    engine, _, _ = migrated
    with engine.begin() as connection:
        handler = user_row(connection)
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Complaint.__table__).values(complaint_values(handler, **{field: bad}))
            )


def test_complaint_nullable_enumerations_accept_null(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        handler = user_row(connection)
        connection.execute(
            insert(Complaint.__table__).values(
                complaint_values(
                    handler, outcome=None, root_cause_category=None, day40_outcome=None
                )
            )
        )


def test_redress_and_revision_have_defaults(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        handler = user_row(connection)
        values = complaint_values(handler)
        del values["revision"]
        connection.execute(insert(Complaint.__table__).values(values))
        row = connection.execute(text("SELECT redress_amount, revision FROM complaints")).one()
        assert float(row[0]) == 0.0 and row[1] == 1


def milestone_values(complaint_id, **overrides):
    values = dict(
        complaint_id=complaint_id,
        type="acknowledgement",
        sequence=1,
        due_date=date(2026, 11, 9),
        created_at=UTC_NOW,
    )
    values.update(overrides)
    return values


def make_complaint_row(connection):
    handler = user_row(connection)
    return connection.execute(
        insert(Complaint.__table__).values(complaint_values(handler))
    ).inserted_primary_key[0]


def test_milestone_is_unique_per_complaint_type_and_sequence(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        connection.execute(insert(Milestone.__table__).values(milestone_values(complaint_id)))
        with pytest.raises(IntegrityError):
            connection.execute(insert(Milestone.__table__).values(milestone_values(complaint_id)))


def test_milestone_sequence_two_is_a_different_row(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        for sequence in (1, 2):
            connection.execute(
                insert(Milestone.__table__).values(
                    milestone_values(complaint_id, type="progress_update", sequence=sequence)
                )
            )


@pytest.mark.parametrize("field, bad", [("type", "reminder"), ("waived_reason", "forgotten")])
def test_milestone_check_constraints_reject_invalid_values(migrated, field, bad):
    engine, _, _ = migrated
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Milestone.__table__).values(milestone_values(complaint_id, **{field: bad}))
            )


def test_milestone_needs_an_existing_complaint_and_correspondence(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(insert(Milestone.__table__).values(milestone_values(999)))
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Milestone.__table__).values(
                    milestone_values(complaint_id, completed_correspondence_id=999)
                )
            )


def correspondence_values(complaint_id, **overrides):
    values = dict(
        complaint_id=complaint_id,
        message_type="acknowledgement",
        recipient_type="complainant",
        recipient_email="n@example.com",
        subject="s",
        body="b",
        template_version="v1",
        status="draft",
        created_at=UTC_NOW,
    )
    values.update(overrides)
    return values


def test_correspondence_accepts_a_draft_with_no_transport(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        connection.execute(
            insert(Correspondence.__table__).values(correspondence_values(complaint_id))
        )


@pytest.mark.parametrize(
    "field, bad",
    [
        ("message_type", "newsletter"),
        ("recipient_type", "insurer"),
        ("status", "delivered"),
        ("transport", "pigeon"),
    ],
)
def test_correspondence_check_constraints_reject_invalid_values(migrated, field, bad):
    engine, _, _ = migrated
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Correspondence.__table__).values(
                    correspondence_values(complaint_id, **{field: bad})
                )
            )


def test_correspondence_needs_an_existing_complaint_and_users(migrated):
    engine, _, _ = migrated
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(insert(Correspondence.__table__).values(correspondence_values(999)))
    with engine.begin() as connection:
        complaint_id = make_complaint_row(connection)
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Correspondence.__table__).values(
                    correspondence_values(complaint_id, authorised_by_id=999)
                )
            )


def test_public_holiday_date_and_calendar_are_unique(migrated):
    engine, _, _ = migrated
    row = dict(date=date(2026, 12, 25), name="Christmas Day", calendar="IE")
    with engine.begin() as connection:
        connection.execute(insert(PublicHoliday.__table__).values(row))
        with pytest.raises(IntegrityError):
            connection.execute(insert(PublicHoliday.__table__).values(row))
