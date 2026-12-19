import threading
import weakref

import pymysql
from flask import current_app, g, has_app_context

CONNECTION_KEYS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")


class DatabaseNotConfigured(RuntimeError):
    pass


class DatabaseManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._settings = weakref.WeakKeyDictionary()
                    instance._opened = 0
                    instance._closed = 0
                    instance._counter_lock = threading.Lock()
                    cls._instance = instance
        return cls._instance

    @classmethod
    def instance(cls):
        return cls()

    @classmethod
    def reset_instance(cls):
        with cls._lock:
            cls._instance = None

    def init_app(self, app):
        self._settings[app] = self._read_settings(app.config)
        app.teardown_appcontext(self.close_connection)
        app.extensions["db_manager"] = self

    @staticmethod
    def _read_settings(config):
        missing = [key for key in CONNECTION_KEYS if key not in config]
        if missing:
            raise DatabaseNotConfigured(f"Missing database settings: {', '.join(missing)}")
        return {
            "host": config["DB_HOST"],
            "port": int(config["DB_PORT"]),
            "user": config["DB_USER"],
            "password": config["DB_PASSWORD"],
            "database": config["DB_NAME"],
        }

    def settings_for(self, app=None):
        if app is None:
            if not has_app_context():
                raise DatabaseNotConfigured("No Flask app context: pass the app explicitly.")
            app = current_app._get_current_object()
        settings = self._settings.get(app)
        if settings is None:
            raise DatabaseNotConfigured("Call DatabaseManager.instance().init_app(app) first.")
        return settings

    def is_configured(self, app):
        return app in self._settings

    def database_name(self, app=None):
        return self.settings_for(app)["database"]

    @property
    def stats(self):
        return {"opened": self._opened, "closed": self._closed}

    def connect(self, app=None):
        connection = pymysql.connect(
            **self.settings_for(app),
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
        with self._counter_lock:
            self._opened += 1
        return connection

    def get_connection(self):
        if "db" not in g:
            g.db = self.connect()
        return g.db

    def close_connection(self, exception=None):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()
            with self._counter_lock:
                self._closed += 1


def get_db():
    return DatabaseManager.instance().get_connection()


def close_db(exception=None):
    DatabaseManager.instance().close_connection(exception)
