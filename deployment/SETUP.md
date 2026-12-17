# Setup (Windows + VS Code)

1. Install **Python 3.11+** (tick "Add python to PATH") and **MySQL 8** (MySQL Installer, remember the root password).
2. Open the project folder in VS Code, then open a terminal (Ctrl + `).
3. Create and activate a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
4. Install packages:
   ```
   pip install -r requirements.txt
   ```
5. Create the database and load the demo data (enter your MySQL root password when asked).
   In PowerShell:
   ```
   Get-Content src\database\schema.sql | mysql -u root -p
   Get-Content src\database\seed.sql | mysql -u root -p
   Get-Content src\database\seed_employer.sql | mysql -u root -p
   Get-Content src\database\seed_cv_applications.sql | mysql -u root -p
   ```
   (Or open the four files in MySQL Workbench and run them in that order.)
   If `mysql` is not recognized, first run:
   `$env:PATH += ";C:\Program Files\MySQL\MySQL Server 8.0\bin"`

   Demo accounts (password for all: `Password123`):
   | Email | Role |
   |---|---|
   | admin@icp.edu | admin |
   | maya@university.edu | student (complete profile) |
   | omar@university.edu | student |
   | laila@university.edu | student (suspended – cannot sign in) |
   | hr@brightworks.com | employer |
   | jobs@niletech.com | employer |
6. Copy `.env.example` to `.env` and set `DB_PASSWORD`.
7. Run the app:
   ```
   python src\run.py
   ```
   Open http://127.0.0.1:5000
8. Run the tests:
   ```
   pytest
   ```

To run everything with Docker instead, see [DOCKER.md](DOCKER.md).

## Configurations (bonus 1B)

The app has three configs: `development` (default), `testing` and `production`, chosen with the `APP_CONFIG` environment variable. Production needs a real `SECRET_KEY`. To run the tests against a real database, build the isolated test database first with `python src/database/test_db.py` (it creates `icp_test_db` and never touches `icp_db`). See `docs/bonus/1B-application-factory.md`.
