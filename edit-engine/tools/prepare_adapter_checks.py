"""Build a mock fixture including an animated audio property."""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from edit_engine.model import write_json
from edit_engine.rules import evaluate
from edit_engine.premiere import export_jsx, export_snapshot_jsx

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
fixtures = runpy.run_path(str(ROOT / 'tests' / 'test_engine.py'))
snapshot = fixtures['fixture']()
snapshot['clips'][-1]['components'][0]['properties'][0]['keys'] = [
    {'ticks': '0', 'value': 0}, {'ticks': '254016000000', 'value': 50}]
plan = evaluate(snapshot, fixtures['PROFILE'], fixtures['decisions'](snapshot))['plan']
write_json(out / 'snapshot.json', snapshot)
export_jsx(snapshot, plan, out / 'dry.jsx')
export_jsx(snapshot, plan, out / 'apply.jsx', True, out / 'mock.prproj')
export_snapshot_jsx(out / 'capture.jsx', out / 'captured.json')
print(out)
