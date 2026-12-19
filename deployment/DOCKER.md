# Run ICP with Docker

Docker starts two containers: **web** (the Flask app served by gunicorn) and **db** (MySQL 8).
The database is created and filled with demo data automatically the first time.

## Requirements
- Docker Desktop (Windows / macOS) or Docker Engine with the Compose plugin (Linux).

## Start
From the project root (the folder with `docker-compose.yml`):
```
docker compose up --build
```
Wait until the log shows `Listening at: http://0.0.0.0:5000`, then open **http://localhost:5000**.

To run it in the background instead, add `-d`:
```
docker compose up --build -d
```

## Demo accounts
Password for all: `Password123`

| Email | Role |
|---|---|
| admin@icp.edu | Administrator |
| maya@university.edu | Student (complete profile) |
| omar@university.edu | Student (has an application) |
| laila@university.edu | Student (suspended) |
| hr@brightworks.com | Employer (approved) |
| jobs@niletech.com | Employer (pending approval) |

## Useful commands
| Command | What it does |
|---|---|
| `docker compose ps` | Show the two containers and their health |
| `docker compose logs -f web` | Follow the app log |
| `docker compose down` | Stop the containers (data is kept) |
| `docker compose down -v` | Stop and delete the database and uploads (next start is fresh) |

## How it works
| File | Purpose |
|---|---|
| `Dockerfile` | Builds the app image from `python:3.11-slim`, installs `requirements.txt` and gunicorn, runs `gunicorn run:app` on port 5000 |
| `docker-compose.yml` | Starts `db` (MySQL 8.0) and `web`. `web` waits until the database is healthy |
| `src/database/schema.sql`, `seed.sql` | Mounted into MySQL's init folder in order: first the schema, then all demo data |
| `.dockerignore` | Keeps `venv`, `.env`, tests and docs out of the image |

The database password comes from `DB_PASSWORD` in your `.env` if it exists, otherwise
`icp_root_password`. `SECRET_KEY` works the same way.

The schema and seed files run only when the database volume is new. After changing them, run
`docker compose down -v` and start again.

## Continuous integration
`.github/workflows/ci.yml` runs on every push and pull request:
1. **Unit tests** – installs the requirements and runs `pytest`.
2. **Docker build and verify** – builds the image, starts both containers, and requests
   `http://localhost:5000/` until it returns **200** (up to 3 minutes). It then requests
   `/opportunities`, which reads from MySQL, and expects **200**. If the app does not start or
   respond, the step fails, the container logs are printed, and the workflow turns red.
