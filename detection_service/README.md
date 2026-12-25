# Detection service

A LangGraph agent that looks for corruption risks around one person in a Neo4j graph of registry data and writes a report in Ukrainian.

## How it works

```mermaid
graph LR
    START --> F[family_builder] --> I[income_assets_analyzer] --> P[proxy_ownership_analyzer] --> S[shell_company_analyzer] --> R[summary_generator] --> END
```

| Node | Question | Writes to the state |
|---|---|---|
| `family_builder` | Who are the relatives, and which person IDs do they have? | `family_relationships`, `person_ids` |
| `income_assets_analyzer` | Can the declared income explain the property and vehicles? | `income_assets_analysis` |
| `proxy_ownership_analyzer` | Does a relative with a low income hold the assets of another one? | `proxy_ownership_analysis` |
| `shell_company_analyzer` | Do companies without real activity pay the family or hold assets? | `shell_company_analysis` |
| `summary_generator` | What does this mean, pattern by pattern? | `corruption_summary` |

The first four nodes run their own loop (`agent/react.py`): the LLM writes Cypher, the `search_graph_db` tool runs it, and the loop ends when the LLM answers with JSON. Without person IDs the three analyses are skipped and their level is `UNKNOWN`. The graph is linear: every node runs once.

The risk rules (thresholds, price ranges, levels) are text in `agent/prompts.py`. The LLM applies them; no code recalculates its numbers.

**Read-only guard.** The tool refuses Cypher with write or procedure keywords and opens the session in read mode. `ALLOW_WRITE_QUERIES=true` switches both off.

**Replaceable parts.** `AgentConfig` takes a `chat_model` and a `query_runner`. The demo and the tests pass stand-ins there; without them the agent uses OpenAI and Neo4j.

## Run

The demo and the full version are in the [root README](../README.md#run). Useful options of the script:

```bash
python scripts/run_corruption_agent.py "<name or tax number>" --output report.json --verbose
```

`AGENT_TYPE=lapa` with `BASE_URL`, `LAPA_API_KEY` and `MODEL_NAME` uses any OpenAI-compatible server instead of OpenAI.

## Load registry data

`scripts/new_nabu_to_csv_2.py` turns the organisers' archive into CSV tables, and `scripts/neo4j_load_from_csv.py` loads the tables into Neo4j. The connection is set at the top of the second script, and by default it clears the database first.
