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
5. Create the database (enter your MySQL root password when asked):
   ```
   mysql -u root -p < src/database/schema.sql
   ```
   (Or open `src/database/schema.sql` in MySQL Workbench and run it.)
6. Copy `.env.example` to `.env` and set `DB_PASSWORD`.
7. Run the app:
   ```
   python src/run.py
   ```
   Open http://127.0.0.1:5000
