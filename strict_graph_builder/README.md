# Strict graph builder

Loads registry files (XML and JSON) into Neo4j by fixed, versioned schemas. No LLM is involved.

## How it works

1. **Canonicalize**: XML, JSON, query strings and log dumps become one JSON shape (`app/services/canonical/`).
2. **Match**: JSONPath predicates pick the schema variant of the document (`app/services/schema/`). No match, or a tie, sends the document to quarantine.
3. **Map**: the variant's mappings turn JSON fields into entities (`app/services/pipeline.py`).
4. **Identify**: the node ID is a hash of the strongest key present: tax number, company code, UNZR, VIN, or full name with birth date. An entity without a key gets an ID that is valid only inside its document.
5. **Link and write**: relationships connect the entities of one document; nodes and relationships go to Neo4j with `MERGE`.

Court decisions and photos in base64 go to MinIO; the node keeps the link.

`scripts/init_schemas.py` defines 11 registers, 21 entities and 25 relationships (`tests/test_init_schemas.py` counts and validates them).

## Run

Needs MongoDB (schemas, logs, quarantine), Neo4j and MinIO; `docker compose up -d` in the repository root starts all three. From the repository root:

```bash
pip install -r strict_graph_builder/requirements.txt
cp strict_graph_builder/.env.example strict_graph_builder/.env

python strict_graph_builder/scripts/init_schemas.py
python strict_graph_builder/scripts/run_batch.py --data-dir <folder with registry files>
python strict_graph_builder/scripts/verify.py --all
```

`scripts/reset_db.py` deletes everything in the configured Neo4j database and in the service's MongoDB collections, without asking.

For a remote MongoDB set `MONGO_URI=<MONGODB_URI>` in `.env`.

One file, without any database, on schemas stored as JSON files:

```bash
python -m strict_graph_builder.app.main <file> --schemas-dir <folder with JSON schemas> --out-dir <output folder>
```

## Limits

- Relationships link every matching pair of entities in a document, so a document about several families is linked too much.
- The merge policies in the schemas are stored but not applied: the last written value wins, and an empty field of a later document erases the earlier value.
- MongoDB connections of the schema registry and the scripts accept invalid TLS certificates.

## License

Internal NABU tool - Not for public distribution
