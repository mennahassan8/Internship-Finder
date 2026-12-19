"""Unit tests for EmployerProfileRepository (fake connection, no MySQL)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app.models.employer_profile import EmployerProfile  # noqa: E402
from app.repositories.employer_profile_repository import (  # noqa: E402
    EmployerProfileRepository,
)
from test_base_repository import FakeConnection  # noqa: E402


def profile_row(profile_id=3, user_id=9, status="pending"):
    return {
        "employer_profile_id": profile_id,
        "user_id": user_id,
        "organization_name": "Brightworks",
        "description": "Software company",
        "industry": "Tech",
        "location": "Cairo",
        "contact_email": "hr@example.com",
        "contact_phone": None,
        "website": None,
        "organization_size": "51-200",
        "verification_status": status,
        "created_at": None,
        "updated_at": None,
        "city": "Cairo",
        "country": "Egypt",
        "organization_type": "National",
    }


def test_get_by_id_and_user_id_return_domain_models_or_none():
    conn = FakeConnection(one=profile_row())
    repo = EmployerProfileRepository(conn)

    profile = repo.get_by_id(3)
    assert isinstance(profile, EmployerProfile)
    assert profile.organization_name == "Brightworks"
    assert conn.cursors[0].calls == [
        ("SELECT * FROM employer_profiles WHERE employer_profile_id = %s", (3,))
    ]

    empty = EmployerProfileRepository(FakeConnection(one=None))
    assert empty.get_by_user_id(99) is None
    assert empty.get_by_id(99) is None


def test_create_is_parameterized_returns_id_and_commits():
    conn = FakeConnection()
    repo = EmployerProfileRepository(conn)

    new_id = repo.create(9, "Brightworks", city="Cairo", country="Egypt")

    assert new_id == 7
    sql, params = conn.cursors[0].calls[0]
    assert sql.startswith("INSERT INTO employer_profiles")
    assert "%s" in sql and "Brightworks" not in sql
    assert params[:2] == (9, "Brightworks")
    assert params[-3:-1] == ("Cairo", "Egypt")
    assert conn.commits == 1

    no_commit = EmployerProfileRepository(conn)
    no_commit.create(10, "Other", commit=False)
    assert conn.commits == 1  # unchanged: service owns the transaction


def test_list_pending_returns_bundles_with_domain_profiles():
    conn = FakeConnection(rows=[
        {**profile_row(), "contact_name": "Sara", "account_email": "sara@example.com"}
    ])
    repo = EmployerProfileRepository(conn)

    bundles = repo.list_pending()

    assert len(bundles) == 1
    assert isinstance(bundles[0]["profile"], EmployerProfile)
    assert bundles[0]["contact_name"] == "Sara"
    assert bundles[0]["account_email"] == "sara@example.com"
    assert "verification_status = 'pending'" in conn.cursors[0].calls[0][0]
    assert conn.commits == 0


def test_set_verification_validates_and_uses_parameters():
    conn = FakeConnection()
    repo = EmployerProfileRepository(conn)

    repo.set_verification(3, "approved")

    assert conn.cursors[0].calls[0] == (
        "UPDATE employer_profiles SET verification_status = %s "
        "WHERE employer_profile_id = %s",
        ("approved", 3),
    )
    assert conn.commits == 1

    try:
        repo.set_verification(3, "bogus")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid status must be rejected")


def test_update_by_user_id_never_changes_verification():
    conn = FakeConnection()
    repo = EmployerProfileRepository(conn)

    repo.update_by_user_id(9, "New name", "Desc", "Tech", "Cairo",
                           "a@b.com", "123", "https://x.test", "51-200",
                           "Cairo", "Egypt", "National")

    sql, params = conn.cursors[0].calls[0]
    assert "verification_status" not in sql
    assert sql.endswith("WHERE user_id = %s")
    assert params[0] == "New name" and params[-1] == 9
    assert conn.commits == 1
