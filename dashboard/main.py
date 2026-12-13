from pathlib import Path
import runpy

# TACTIX launcher: main_compact.py is the latest full dashboard version.
app_path = Path(__file__).resolve().parent / "main_compact.py"
if not app_path.exists():
    raise FileNotFoundError(f"Could not find the latest TACTIX app: {app_path}")
runpy.run_path(str(app_path), run_name="__main__")
