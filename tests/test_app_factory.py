import pytest

from app import create_app
from app.config import (CONFIGS, DevelopmentConfig, ProductionConfig, TestingConfig,
                        get_config)
from database.test_db import for_test_database, split_statements


def test_development_config():
    app = create_app("development")
    assert app.config["DEBUG"] is True
    assert app.config["TESTING"] is False
    assert app.config["CSRF_ENABLED"] is True
    assert app.config["CONFIG_NAME"] == "DevelopmentConfig"


def test_testing_config_uses_isolated_database():
    app = create_app("testing")
    assert app.config["TESTING"] is True
    assert app.config["CSRF_ENABLED"] is False
    assert app.config["DB_NAME"] == "icp_test_db"
    assert app.config["DB_NAME"] != DevelopmentConfig.DB_NAME


def test_production_refuses_default_secret_key(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "dev-secret-key")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")


def test_production_config_with_real_secret(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-long-random-production-key")
    app = create_app("production")
    assert app.config["DEBUG"] is False
    assert app.config["TESTING"] is False
    assert app.config["CSRF_ENABLED"] is True


def test_unknown_config_name_is_rejected():
    with pytest.raises(ValueError, match="Unknown config"):
        create_app("staging")


def test_config_name_comes_from_environment(monkeypatch):
    monkeypatch.setenv("APP_CONFIG", "testing")
    assert get_config() is TestingConfig
    monkeypatch.delenv("APP_CONFIG")
    assert get_config() is DevelopmentConfig


def test_testing_config_refuses_a_non_test_database(monkeypatch):
    monkeypatch.setattr(TestingConfig, "DB_NAME", "icp_db")
    with pytest.raises(RuntimeError, match="must contain 'test'"):
        create_app("testing")


@pytest.mark.parametrize("name", sorted(CONFIGS))
def test_every_config_registers_the_same_blueprints(monkeypatch, name):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-long-random-production-key")
    app = create_app(name)
    assert {"auth", "student", "notification", "employer_approval",
            "account_admin"} <= set(app.blueprints)


def test_each_app_is_independent():
    first, second = create_app("testing"), create_app("development")
    first.config["MARKER"] = "only-first"
    assert "MARKER" not in second.config


def test_sql_splitter_keeps_semicolons_inside_strings():
    sql = "-- note\nINSERT INTO t VALUES ('a;b');\nSELECT 'it''s';\nSELECT 1"
    assert split_statements(sql) == ["INSERT INTO t VALUES ('a;b')", "SELECT 'it''s'", "SELECT 1"]


def test_schema_statements_are_pointed_at_the_test_database():
    assert for_test_database("USE icp_db", "icp_test_db") == "USE `icp_test_db`"
    created = for_test_database("CREATE DATABASE IF NOT EXISTS icp_db\n  CHARACTER SET utf8mb4",
                                "icp_test_db")
    assert created.startswith("CREATE DATABASE IF NOT EXISTS `icp_test_db`")
