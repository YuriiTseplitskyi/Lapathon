# Schema updater

FastAPI service that asks an LLM to map a registry document of an unknown format onto the known entities.

## How it works

`POST /api/v1/process-checkpoint?id=<document_id>`:

1. reads the document from MongoDB and the known entities from the entities collection;
2. asks the LLM for a mapping (JSONPath to entity property) and for new fields;
3. runs every JSONPath of the answer on the document and answers 400 if one finds nothing;
4. saves the extended entities and the mapping as new versions under `registry_storage/`.

The result stays in files. Copying it to MongoDB, where `strict_graph_builder` reads its schemas, is a manual step.

## Run

```bash
cd schema_updater
pip install -r requirements.txt
cp .env.example .env    # API_KEY, MONGO_URI
python main.py
```

API docs: `http://localhost:8000/docs`. The MongoDB connection uses TLS, so the plain local MongoDB of `docker-compose.yaml` does not work here.
