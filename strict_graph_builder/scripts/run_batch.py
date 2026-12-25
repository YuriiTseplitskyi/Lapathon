import sys
import logging
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# Make the strict_graph_builder package importable
BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(BASE_DIR))

from strict_graph_builder.app.core.settings import Settings
from strict_graph_builder.app.services.pipeline import IngestionPipeline

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

def load_env():
    if ENV_PATH.exists():
        load_dotenv(ENV_PATH)
        logger.info(f"Loaded .env from {ENV_PATH}")

def find_files(data_dir: Path) -> List[Path]:
    files = []
    for ext in ["**/*.xml", "**/*.json"]:
        for p in data_dir.glob(ext):
            if p.is_file():
                # Skip system/metadata files
                if p.name in ["index.xml", "index.json"]:
                    continue
                # Unknown formats are not filtered here: the pipeline quarantines them
                files.append(p)
    return files

_worker_pipeline = None

def init_worker(settings_dict):
    global _worker_pipeline
    from strict_graph_builder.app.core.settings import Settings
    from strict_graph_builder.app.services.pipeline import IngestionPipeline
    
    # Initialize once per process
    s = Settings(**settings_dict)
    _worker_pipeline = IngestionPipeline(s)

def process_one_file(file_path_str: str, settings_dict: dict):
    # Reuse global pipeline
    try:
        if _worker_pipeline is None:
             return {"status": "error", "error": "Worker pipeline not initialized"}
        
        return _worker_pipeline.ingest_file(file_path_str)
    except Exception as e:
        import traceback
        return {"status": "error", "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()}


def run_batch(data_dir_str: str):
    load_env()
    
    data_dir = Path(data_dir_str).resolve()
    if not data_dir.exists():
        logger.error(f"Data directory not found: {data_dir}")
        return

    settings = Settings(data_dir=data_dir)
    # A batch run always writes to MongoDB and Neo4j
    settings.schema_backend = "mongo"
    settings.graph_sink = "neo4j"
    settings.log_backend = "mongo"
    
    pipeline = IngestionPipeline(settings)
    # Propagate run_id to settings so workers use the same ID
    settings.run_id = pipeline.run_id
    
    files = find_files(data_dir)
    logger.info(f"Found {len(files)} files to ingest in {data_dir}")
    
    success_count = 0
    fail_count = 0
    
    # Each worker process opens its own pipeline and database connections
    settings_dict = settings.model_dump() if hasattr(settings, 'model_dump') else settings.dict()
    
    # Keeps the number of open database connections low
    max_workers = 5
    
    import concurrent.futures
    
    logger.info(f"Starting parallel ingestion with {max_workers} workers (Run ID: {pipeline.run_id})...")
    
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers, initializer=init_worker, initargs=(settings_dict,)) as executor:
        futures = {executor.submit(process_one_file, str(p), settings_dict): p for p in files}
        
        for future in concurrent.futures.as_completed(futures):
            fpath = futures[future]
            try:
                result = future.result()
                status = result.get("status")
                if status == "success":
                    success_count += 1
                    logger.info(f"[{success_count+fail_count}/{len(files)}] SUCCESS {fpath.name}")
                else:
                    fail_count += 1
                    err_msg = result.get("error") or result.get("reason")
                    logger.warning(f"[{success_count+fail_count}/{len(files)}] {status.upper()} {fpath.name}: {err_msg}")
                    if "traceback" in result:
                         logger.debug(f"Traceback for {fpath.name}:\n{result['traceback']}")
            except Exception as e:
                fail_count += 1
                logger.error(f"  -> EXCEPTION {fpath.name}: {e}")

    logger.info("Batch ingestion finished.")
    logger.info(f"Total: {len(files)}, Success: {success_count}, Failed/Quarantined: {fail_count}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True, help="Folder with the registry files")
    args = parser.parse_args()
    
    run_batch(args.data_dir)
