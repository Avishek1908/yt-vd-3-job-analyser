"""
Daily orchestrator — runs the full Mind-Gather pipeline:
  1. Scrape jobs from all sources
  2. Extract skills using AI
  3. Analyze and rank skills
  4. Generate PDF report and email it

Usage: python tools/run_daily.py
"""

import os
import shutil
import sys
import traceback
from datetime import datetime, timezone

# Add tools/ to path so imports work
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(TOOLS_DIR)
sys.path.insert(0, TOOLS_DIR)

TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
LOG_FILE = os.path.join(TMP_DIR, f"run_log_{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.txt")

# Analysis files for trend tracking
ANALYSIS_FILE = os.path.join(TMP_DIR, "analysis.json")
ANALYSIS_PREV = os.path.join(TMP_DIR, "analysis_prev.json")


class Logger:
    """Write to both stdout and log file."""

    def __init__(self, log_path: str):
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        self.log_file = open(log_path, "w", encoding="utf-8")
        self.stdout = sys.stdout

    def write(self, message):
        self.stdout.write(message.encode("cp1252", errors="replace").decode("cp1252"))
        self.log_file.write(message)
        self.log_file.flush()

    def flush(self):
        self.stdout.flush()
        self.log_file.flush()

    def close(self):
        self.log_file.close()


def run_pipeline():
    os.makedirs(TMP_DIR, exist_ok=True)

    logger = Logger(LOG_FILE)
    sys.stdout = logger

    start_time = datetime.now(timezone.utc)
    print(f"{'='*60}")
    print(f"  Mind-Gather Daily Pipeline")
    print(f"  Started: {start_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"{'='*60}\n")

    # Preserve previous analysis for trend tracking
    if os.path.exists(ANALYSIS_FILE):
        shutil.copy2(ANALYSIS_FILE, ANALYSIS_PREV)
        print("[Setup] Saved previous analysis for trend comparison\n")

    stages = [
        ("Stage 1: Scrape Jobs", "scrape_jobs"),
        ("Stage 2: Extract Skills", "extract_skills"),
        ("Stage 3: Analyze Skills", "analyze_skills"),
        ("Stage 4: Generate Report", "generate_report"),
    ]

    failed = False
    for stage_name, module_name in stages:
        print(f"\n{'─'*50}")
        print(f"  {stage_name}")
        print(f"{'─'*50}\n")

        try:
            module = __import__(module_name)
            module.main()
        except SystemExit as e:
            if e.code != 0:
                print(f"\n[FAILED] {stage_name} exited with code {e.code}")
                failed = True
                break
        except Exception:
            print(f"\n[FAILED] {stage_name}")
            traceback.print_exc()
            failed = True
            break

    # Summary
    end_time = datetime.now(timezone.utc)
    duration = (end_time - start_time).total_seconds()

    print(f"\n{'='*60}")
    if failed:
        print(f"  Pipeline FAILED after {duration:.1f}s")
        print(f"  Check log: {LOG_FILE}")
    else:
        print(f"  Pipeline COMPLETED in {duration:.1f}s")
    print(f"  Finished: {end_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"{'='*60}")

    sys.stdout = logger.stdout
    logger.close()

    return 0 if not failed else 1


if __name__ == "__main__":
    exit_code = run_pipeline()
    sys.exit(exit_code)
