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
