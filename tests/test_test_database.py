import pymysql
import pytest

from app import create_app
from app.config import TestingConfig
from conftest import TEST_PASSWORD
from database.test_db import reset_test_database


def _mysql_available():
    try:
        pymysql.connect(host=TestingConfig.DB_HOST, port=TestingConfig.DB_PORT,
                        user=TestingConfig.DB_USER, password=TestingConfig.DB_PASSWORD,
                        connect_timeout=2).close()
        return True
    except pymysql.MySQLError:
        return False


pytestmark = pytest.mark.skipif(not _mysql_available(), reason="MySQL test server not reachable")


@pytest.fixture(scope="module")
def mysql_client():
    reset_test_database()
    app = create_app("testing")
    return app.test_client()


def _count_users(database, email):
    conn = pymysql.connect(host=TestingConfig.DB_HOST, port=TestingConfig.DB_PORT,
                           user=TestingConfig.DB_USER, password=TestingConfig.DB_PASSWORD,
                           database=database)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM users WHERE email = %s", (email,))
            return cur.fetchone()[0]
    finally:
        conn.close()


def test_test_database_has_schema_and_seed_data(mysql_client):
    resp = mysql_client.get("/opportunities")
    assert resp.status_code == 200
    assert _count_users("icp_test_db", "admin@icp.edu") == 1


def test_writes_go_to_the_test_database_only(mysql_client):
    email = "isolation.check@example.com"
    resp = mysql_client.post("/register", data={
        "full_name": "Isolation Check", "email": email,
        "password": TEST_PASSWORD, "role": "student"})
    assert resp.status_code == 302
    assert _count_users("icp_test_db", email) == 1
    try:
        assert _count_users(TestingConfig.DB_NAME.replace("_test", ""), email) == 0
    except pymysql.MySQLError:
        pass


def test_keyword_search_works_on_a_fresh_test_database(mysql_client):
    assert mysql_client.get("/opportunities?q=python").status_code == 200


def test_one_real_connection_per_request(mysql_client):
    from app.db import DatabaseManager

    manager = DatabaseManager.instance()
    before = manager.stats
    assert mysql_client.get("/opportunities?q=python").status_code == 200
    after = manager.stats
    assert after["opened"] - before["opened"] == 1
    assert after["closed"] - before["closed"] == 1


def test_repositories_against_real_mysql(mysql_client):
    from werkzeug.security import check_password_hash

    from app.repositories import NotificationRepository, StudentProfileRepository, UserRepository

    with mysql_client.application.app_context():
        users, profiles, notes = UserRepository(), StudentProfileRepository(), NotificationRepository()
        user_id = users.create("Repo Check", "repo.check@example.com", "StrongPass123!", "student")
        assert users.find_by_email("REPO.CHECK@example.com").user_id == user_id
        users.update_password(user_id, "NewStrong456!")
        assert check_password_hash(users.get_by_id(user_id).password_hash, "NewStrong456!")
        assert users.set_status(user_id, "suspended") == 1
        assert users.get_by_id(user_id).is_suspended()

        profile = profiles.get_or_create(user_id)
        profile.university = "Zewail City"
        profiles.update(profile)
        assert profiles.get_by_user_id(user_id).university == "Zewail City"

        first = notes.create(user_id, "application_status", "First")
        notes.create(user_id, "interview_scheduled", "Second")
        assert notes.unread_count(user_id) == 2
        notes.mark_read(first, user_id)
        assert notes.unread_count(user_id) == 1
        assert notes.find_for_user(first, user_id + 999) is None
        assert notes.mark_all_read(user_id) == 1
        assert [n.is_unread() for n in notes.list_for_user(user_id)] == [False, False]
