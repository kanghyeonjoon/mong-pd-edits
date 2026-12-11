"""Bundled rule engine entrypoint. Run it instead of rereading full snapshot JSON."""
from pathlib import Path
import sys
from edit_engine.__main__ import main

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "analyze" and not any(a == "--profile" or a.startswith("--profile=") for a in sys.argv):
        sys.argv.extend(["--profile", str(Path(__file__).resolve().parents[1] / "assets" / "ep9-rules.json")])
    sys.exit(main())
