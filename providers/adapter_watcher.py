"""
Adapter Watcher — default CMD for the hr-rag-adapter container.

Watches /shared/jobs/ for spec files dropped by EvalHub's LocalRuntime,
then runs HRRagAdapter for each one.

No HTTP server required. Communication is purely file-based:
  EvalHub  → drops spec file: cp $EVALHUB_JOB_SPEC_PATH /shared/jobs/
  Watcher  → picks up file, sets EVALHUB_JOB_SPEC_PATH, calls adapter
  Adapter  → reports results via SDK callbacks → POST localhost:8080 (EvalHub)

Both containers share localhost via the pod's network namespace.
"""

import logging
import os
import time
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("adapter-watcher")

WATCH_DIR = Path(os.getenv("ADAPTER_WATCH_DIR", "/shared/jobs"))
POLL_INTERVAL = float(os.getenv("ADAPTER_POLL_INTERVAL", "0.5"))


def process_spec(spec_file: Path) -> None:
    os.environ["EVALHUB_JOB_SPEC_PATH"] = str(spec_file)
    logger.info("Processing %s", spec_file.name)
    try:
        from providers.hr_rag_adapter import main as run_adapter
        run_adapter()
        logger.info("Completed %s", spec_file.name)
    except Exception as exc:
        logger.error("Failed %s: %s", spec_file.name, exc, exc_info=True)
    finally:
        spec_file.unlink(missing_ok=True)


def main() -> None:
    WATCH_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Adapter watcher ready — watching %s every %.1fs", WATCH_DIR, POLL_INTERVAL)
    while True:
        specs = sorted(WATCH_DIR.glob("*.json"))
        for spec_file in specs:
            process_spec(spec_file)
        if not specs:
            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
