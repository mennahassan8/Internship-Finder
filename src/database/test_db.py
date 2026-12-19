import os
import re
import sys

import pymysql

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from app.config import TestingConfig

SQL_FILES = ("schema.sql", "seed.sql")
MAIN_DB_NAME = "icp_db"


def split_statements(sql):
    statements, current, quote = [], [], None
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    text = "\n".join(lines)
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            current.append(ch)
            if ch == "\\" and i + 1 < len(text):
                current.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    current.append(text[i + 1])
                    i += 2
                    continue
                quote = None
        elif ch in ("'", '"', "`"):
            quote = ch
            current.append(ch)
        elif ch == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
        else:
            current.append(ch)
        i += 1
    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def for_test_database(statement, db_name):
    statement = re.sub(r"\bUSE\s+`?icp_db`?", f"USE `{db_name}`", statement, flags=re.I)
    return re.sub(r"(CREATE DATABASE IF NOT EXISTS)\s+`?icp_db`?", rf"\1 `{db_name}`",
                  statement, flags=re.I)


def reset_test_database(config=TestingConfig, sql_files=SQL_FILES):
    config.validate()
    db_name = config.DB_NAME
    if db_name == MAIN_DB_NAME:
        raise RuntimeError("Refusing to reset the main database.")
    conn = pymysql.connect(host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
                           password=config.DB_PASSWORD, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{db_name}`")
            for name in sql_files:
                with open(os.path.join(HERE, name), encoding="utf-8") as handle:
                    for statement in split_statements(handle.read()):
                        cur.execute(for_test_database(statement, db_name))
    finally:
        conn.close()
    return db_name


if __name__ == "__main__":
    print(f"Test database '{reset_test_database()}' is ready.")
