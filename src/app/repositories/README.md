# Repository conventions (bonus 1C)

All SQL lives in this package. Models are plain domain objects; controllers
call repositories (directly or through a service) and never touch storage.

## Naming

| Item | Convention | Example |
| --- | --- | --- |
| Folder | `src/app/repositories/` | this folder |
| File | `<entity>_repository.py` | `employer_profile_repository.py` |
| Class | `<Entity>Repository` | `EmployerProfileRepository` |
| Standard methods | `get_by_id`, `get_all`, `add`/`create`, `update`, `delete`, `find_by_...` | `get_by_id(employer_profile_id)` |
| Domain methods | keep existing names when moving code | `list_open()`, `record()` |

## Return types

Repositories return **domain model objects or `None`**, lists of models, or
small dict bundles that contain domain models and plain display values (for
example `{"report": Report, "opportunity": Opportunity, "employer_name": str}`).
They never return raw DB rows to controllers.

## Using a repository

```python
from ..repositories.employer_profile_repository import EmployerProfileRepository

repo = EmployerProfileRepository()          # uses app.db.get_db() in the request
profile = repo.get_by_user_id(user_id)      # -> EmployerProfile or None
```

`BaseRepository.__init__(db=...)` also accepts a connection object or a
provider callable. This lets a future Singleton DB manager be injected, and
lets unit tests inject a fake connection. The connection is resolved **at call
time**, so Flask's per-request `g.db` keeps working.

## SQL and transactions

- Always parameterized: `%s` placeholders and a params tuple. Never format
  user input into the SQL string. Identifiers that cannot be parameterized
  (e.g. an `IN` placeholder count) may be built from trusted counts only.
- `BaseRepository._execute()` commits by default and rolls back + re-raises on
  error. Pass `commit=False` when a service owns the transaction.
- `_fetch_one()`/`_fetch_all()` are read-only and do not commit.
- A service that spans several repositories creates the repositories with the
  **same connection**, calls their methods with `commit=False`, then commits
  once or rolls back once. The service owns the transaction; repositories do
  not call `get_db()` for that case.

## Controller rule

Controllers use validation helpers on the model (e.g. `Opportunity.clean()`),
but every read/write goes through a repository. A controller must not import
`get_db`, open a cursor, or contain SQL. During migration, model methods that
still exist are zero-SQL compatibility shims marked:
`TODO(bonus): remove once callers use the repository`.
