"""Start a headless LOCAL server, check health/HTML, then stop only that process."""

import os
import argparse
import csv
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urljoin
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]


def walk(node):
    yield node
    for child in node.get("children", []):
        yield from walk(child)


def check_planner(base, demo=False):
    """Exercise the real server protocol; this is not a browser visual test."""
    with urlopen(base+"/_stcore/agent/openapi.json",timeout=5) as response:
        protocol=json.load(response)
    assert protocol["info"]["x-streamlit-agent-api"]=="available"
    assert "InteractRequest" in protocol["components"]["schemas"]
    def interact(**payload):
        request=Request(base+"/_stcore/agent/interact",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
        with urlopen(request,timeout=30) as response:
            snapshot=json.load(response)
        errors=[n for n in walk(snapshot["tree"]) if n["type"] in ["exception","error"]]
        assert snapshot["status"]=="ready" and not errors, errors
        return snapshot
    snapshot=interact()
    session=snapshot["session_id"]
    if demo:
        for page in snapshot["pages"]:
            interact(session_id=session,page=page["url_path"])
    inventory=next(p["url_path"] for p in snapshot["pages"] if p["title"]=="Inventory Decision Support")
    snapshot=interact(session_id=session,page=inventory)
    assert not any(n.get("key")=="planner_download_daily" for n in walk(snapshot["tree"]))
    interact(session_id=session,widget_state={"planner_mode":"Shared custom inputs"})
    product = "DEMO_001" if demo else "FOODS_3_090"
    snapshot=interact(session_id=session,widget_state={"planner_products":[product],"planner_on_hand_units":50},trigger={"key":"planner_calculate"})
    nodes={n.get("key"):n for n in walk(snapshot["tree"]) if n.get("key")}
    downloads={}
    names=["daily","demand","comparison","orders","pending_orders","recommendations","assumptions"]
    assert {key for key in nodes if key.startswith("planner_download_") }=={f"planner_download_{name}" for name in names}
    for name in names:
        node=nodes[f"planner_download_{name}"]
        url=urljoin(base+"/_stcore/agent/interact",node["props"]["url"])
        with urlopen(url,timeout=5) as response:
            downloads[name]=list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig"))))
    assert len(downloads["demand"])==28 and len(downloads["daily"])==56
    assert len({(r["item_id"],r["store_id"],r["date_key"]) for r in downloads["demand"]})==28
    assert "observed_sales_proxy_units" not in downloads["daily"][0]
    assert {r["policy"] for r in downloads["comparison"]}==({"Demo level forecast","Demo seasonal repeat"} if demo else {"LightGBM","Seasonal naive"})
    if demo:
        assert all(row["data_provenance"]=="synthetic_formula_v1" for rows in downloads.values() for row in rows)
    interact(session_id=session,page="")
    snapshot=interact(session_id=session,page=inventory)
    nodes={n.get("key"):n for n in walk(snapshot["tree"]) if n.get("key")}
    assert nodes["planner_on_hand_units"]["value"]==50 and "planner_download_daily" in nodes
    snapshot=interact(session_id=session,trigger={"key":"planner_reset"})
    assert not any(n.get("key")=="planner_download_daily" for n in walk(snapshot["tree"]))
    print("PASS: running agent API navigation, scenario submit, 7 download controls, CSV grains, session persistence and reset.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planner",action="store_true",help="Also drive the scenario form through the localhost-only agent API")
    parser.add_argument("--demo",action="store_true",help="Use synthetic mode in the child server only")
    options=parser.parse_args()
    # Dynamic port avoids colliding with the user's existing application server.
    with socket.socket() as port_probe:
        port_probe.bind(("127.0.0.1",0))
        port=port_probe.getsockname()[1]
    command=[sys.executable,"-m","streamlit","run",str(ROOT/"app/main.py"),
             "--server.headless=true","--server.address=127.0.0.1",f"--server.port={port}",
             "--browser.gatherUsageStats=false"]
    if options.planner:
        command.append("--server.enableAgentApi=true")
    with tempfile.TemporaryFile(mode="w+") as log:
        environment = {**os.environ, "SMARTRETAIL_MODE": "demo" if options.demo else "local"}
        process=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        try:
            deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                if process.poll() is not None:
                    raise RuntimeError("Server exited before becoming healthy")
                try:
                    with urlopen(f"http://127.0.0.1:{port}/_stcore/health",timeout=1) as response:
                        if response.status==200 and response.read().decode().strip()=="ok":
                            break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError("Server health timeout")
            with urlopen(f"http://127.0.0.1:{port}/",timeout=5) as response:
                if response.status!=200 or b"Streamlit" not in response.read():
                    raise RuntimeError("Application HTML response failed")
            print("PASS: local headless Streamlit health=200/ok, application HTML=200.")
            if options.planner:
                check_planner(f"http://127.0.0.1:{port}", demo=options.demo)
            log.flush()
            log.seek(0)
            console=log.read()
            if "Traceback" in console or "WARNING" in console:
                raise RuntimeError(f"Unexpected runtime console warning/traceback:\n{console}")
            print("Browser JavaScript, visual layout and Plotly interactions still require manual checks.")
        except Exception:
            log.seek(0)
            print(log.read())
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__=="__main__":
    main()
