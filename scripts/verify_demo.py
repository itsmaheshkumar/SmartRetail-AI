"""Exercise an isolated code-only demo with the chosen Python environment.

Copies only app/src Python and app requirements to a temporary directory.
No raw/processed data, models, exports, config, PBIX or secrets are copied.
"""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

CHECK = r'''
from pathlib import Path
from streamlit.testing.v1 import AppTest
from app.runtime import NOTICE
from app.data import load_sales, load_forecasts, load_inventory
root = Path.cwd()
assert all(not (root/p).exists() for p in ['data','models','config','powerbi','.streamlit'])
sales, forecasts, tables = load_sales(), load_forecasts(), load_inventory()
assert len(sales)==2160 and len(forecasts)==336 and len(tables['inventory_daily'])==672
assert set(sales.store_id)=={'DEMO_STORE'} and sales.item_id.str.startswith('DEMO_').all()
at = AppTest.from_file(root/'app/main.py', default_timeout=30).run()
assert not at.exception and not at.error
assert any(NOTICE in w.value for w in at.warning)
for page in ['views/products.py','views/forecasts.py','views/inventory.py']:
    at.switch_page(page).run()
    assert not at.exception and not at.error, page
    assert sum(NOTICE in e.value for e in [*at.warning,*at.info]) == 1
at.selectbox(key='planner_mode').select('Shared custom inputs').run()
at.multiselect(key='planner_products').set_value(['DEMO_001','DEMO_002'])
at.number_input(key='planner_on_hand_units').set_value(20)
at.button(key='planner_calculate').click().run()
assert not at.exception and not at.error
result = at.session_state['planner_result']
assert len(result['demand'])==56 and len(result['daily'])==112
for name in ['comparison','daily','demand','recommendations','orders','pending_orders','assumptions']:
    assert 'data_provenance' in result[name].columns
    assert result[name].data_provenance.eq('synthetic_formula_v1').all()
    assert 'data_provenance' in result[name].to_csv(index=False)
assert 'observed_sales_proxy_units' not in result['daily']
signature = result['signature']
at.switch_page('views/sales.py').run()
at.switch_page('views/inventory.py').run()
assert at.session_state['planner_result']['signature']==signature
at.button(key='planner_reset').click().run()
assert not at.exception and not at.error and 'planner_result' not in at.session_state
assert all(not (root/p).exists() for p in ['data','models','config','powerbi'])
print('PASS: code-only clean-room demo: four pages, scenario, CSV serialization, navigation and reset; no private files.')
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Also run the real server/download smoke in the clean room")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="smartretail-demo-") as temporary:
        target = Path(temporary)
        for directory in ["app", "src"]:
            shutil.copytree(ROOT/directory, target/directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        environment = {**os.environ, "SMARTRETAIL_MODE": "demo", "PYTHONUTF8": "1"}
        subprocess.run([sys.executable, "-c", CHECK], cwd=target, env=environment, check=True)
        if options.smoke:
            (target/"scripts").mkdir()
            shutil.copy2(ROOT/"scripts/smoke_streamlit.py", target/"scripts/smoke_streamlit.py")
            subprocess.run([sys.executable, str(target/"scripts/smoke_streamlit.py"), "--planner", "--demo"], cwd=target, env=environment, check=True)


if __name__ == "__main__":
    main()
