# Lapathon

An AI agent that turns public-registry data into a graph and finds corruption risks: assets that the declared income cannot explain, property held by relatives, shell companies. Built by a team at the LAPATHON 2026 hackathon, in the track of the National Anti-Corruption Bureau of Ukraine (NABU). It is a hackathon prototype, not a NABU product.

```mermaid
flowchart LR
    files["Registry files<br/>XML, JSON"]
    strict["strict_graph_builder<br/>fixed schemas"]
    person["person_graph_builder<br/>LLM extraction"]
    csv["CSV scripts<br/>detection_service/scripts"]
    updater["schema_updater<br/>LLM proposes mappings"]
    neo[("Neo4j")]
    profile["profile_creator<br/>JSON and PDF profile"]
    report["Risk report<br/>in Ukrainian"]

    subgraph agent["detection_service: LangGraph agent"]
        direction TB
        family["Family builder"] --> income["Income vs assets"] --> proxy["Proxy ownership"] --> shell["Shell companies"] --> summary["Summary"]
    end

    files --> strict --> neo
    files --> person --> neo
    files --> csv --> neo
    updater -. "manual step" .-> strict
    neo --> profile
    neo <-- "read-only Cypher" --> agent
    agent --> report
```

## Result

3rd place in the NABU track.

The quality of the findings was not measured: there was no labelled set of cases, so this repository gives no accuracy numbers.

## How it works

1. A builder turns registry files into a graph of people, income, property, vehicles, companies and civil events.
2. The agent gets a name or a tax number. Its first node finds the relatives; three more nodes check one risk pattern each.
3. In each of these nodes the LLM writes Cypher queries, reads the answers and returns JSON. A guard lets only read queries through.
4. The last node writes a short summary of each pattern in Ukrainian: risk level, description, main suspect, people involved.

A finding is a hint for an investigator, not proof.

## Structure

```
detection_service/      the corruption-detection agent, its demo, CSV loading scripts
strict_graph_builder/   registry files -> Neo4j by fixed schemas, no LLM
person_graph_builder/   files about one person -> graph, extracted by an LLM
schema_updater/         API: an LLM proposes the mapping for an unknown file format
profile_creator/        API: profile of one person as JSON or PDF
docker-compose.yaml     Neo4j, MongoDB and MinIO for local use
```

Each folder has its own README and `requirements.txt`.

## Run

### Demo: no key, no database

Python 3.12, from a fresh clone:

```bash
pip install -r requirements.txt
python detection_service/demo/run_demo.py
```

The real agent graph runs on an invented family of five. **The LLM and the database are stand-ins**: the queries and the answers were written by hand, so the findings in the output are not a result. The demo shows how the nodes, the shared state, the query guard and the JSON parsing work together.

```
Cypher queries sent through the tool: 8
Person IDs in the family network:     D1, D2, D3, D4, D5, D6
Income vs assets, risk level:         CRITICAL
Proxy ownership, confidence level:    CRITICAL
Shell companies, confidence level:    CRITICAL
```

### Full version: OpenAI key and Neo4j

```bash
docker compose up -d neo4j
cp detection_service/.env.example detection_service/.env    # set OPENAI_API_KEY

python detection_service/demo/load_neo4j.py                 # the same invented family
python detection_service/scripts/run_corruption_agent.py "ПРИКЛАДЕНКО ТЕСТ ЗРАЗКОВИЧ"
```

The query results go to the LLM provider. Do not load data about real people that you may not share.

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest && python -m pytest profile_creator
```

The tests are offline and need no key. `profile_creator` runs separately because it and `schema_updater` both name their package `app`.

## Data

The organisers gave the registry data to the participants. It is not in this repository. The only data here is `detection_service/demo/family.json`, which is invented.

## My part

| Who | Part |
|---|---|
| [@YuriiTseplitskyi](https://github.com/YuriiTseplitskyi) | `detection_service/agent`: the LangGraph graph, nodes, prompts, graph tool; the script that runs it; the demo and its tests |
| [@mksm-k](https://github.com/mksm-k) | `strict_graph_builder`, `person_graph_builder`, the CSV scripts in `detection_service/scripts` |
| [@linndfors](https://github.com/linndfors) | `schema_updater`, `profile_creator` |

The agent was moved to its present folder in one commit, so `git blame` on the older lines names the person who moved it. `git log --full-history -- agent` shows its original history.

## Limits

- In its present state the agent was run only with the stand-ins, not with a real LLM or Neo4j. The full version above, including `load_neo4j.py`, follows the code but is untested in this state. The other services were tested offline only.
- The builders and the agent are not connected end to end. The agent's prompts expect the graph of the CSV loader with `person_id` as a list, the result of merging duplicate people. The loader writes a single value, and the merging step is not in the repository.
- The LLM estimates asset values from price ranges in the prompt and does the arithmetic itself. No code checks its numbers.
- The summary node sees at most 2,000 characters of each analysis.

## License

No licence is granted yet: this is team work, and all authors have to agree on one.
