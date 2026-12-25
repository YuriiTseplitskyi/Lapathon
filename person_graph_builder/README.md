# Person graph builder

Builds a graph from the XML files about one person or a small group. An LLM extracts the entities and relationships, so no schema has to exist before.

## How it works

1. **Extract** (`main.py`, `pipeline.py`, `extractor.py`): the LLM returns entities and relationships for each file. New entity types join the schema of the run and are offered to the LLM for the next files.
2. **Write merge rules** (`generate_resolution_rules.py`): the LLM sees up to 15 entities of each type and names the fields that identify one.
3. **Merge** (`resolve_entities.py`): plain code merges entities whose identifying fields are equal and moves their relationships.
4. **Import** (`import_to_neo4j.py`): writes the merged graph to Neo4j, or the raw one if step 3 was skipped.

`discovery.py` is a separate helper that proposes entity types from sample files; its input folders are set in the file.

## Run

From the repository root:

```bash
pip install -r person_graph_builder/requirements.txt
cp person_graph_builder/.env.example person_graph_builder/.env    # OPENAI_API_KEY

python -m person_graph_builder.main --run-id demo --data-dir <folder with XML files>
python -m person_graph_builder.generate_resolution_rules --run-id demo
python -m person_graph_builder.resolve_entities --run-id demo
python -m person_graph_builder.import_to_neo4j --run-id demo
```

Everything of a run is in `person_graph_builder/outputs/<run-id>/`: `output/` (raw graph), `schemas/` (entity types and merge rules), `resolved_graph/`, `logs/` (LLM requests, with `--store-logs`).

The models are set in `config.py`; extraction can use another OpenAI-compatible server through `EXTRACTOR_MODEL` and `EXTRACTOR_BASE_URL`.

## Limits

- The content of the files is sent to the LLM provider.
- An answer that is not valid JSON is skipped: the file adds nothing to the graph and only a console line tells it.
