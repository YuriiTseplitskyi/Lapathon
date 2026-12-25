# Profile creator

FastAPI service that collects what the graph knows about one person and returns it as JSON or as a PDF in Ukrainian.

| Endpoint | Returns |
|---|---|
| `GET /api/v1/profiles/{rnokpp}` | JSON profile: addresses, payers, vehicles, property, income, court cases, family |
| `GET /api/v1/profiles/{rnokpp}/pdf` | the same as a PDF |

`rnokpp` is the person's tax number.

## Run

```bash
cd profile_creator
pip install -r requirements.txt
cp .env.example .env    # Neo4j credentials
python main.py
```

API docs: `http://localhost:8000/docs`.

## Limits

- The API has no authentication.
- Former names are never filled: the query collects them but does not return them.
