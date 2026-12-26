import json,subprocess
from pathlib import Path
def research(samples):
    root=Path(__file__).resolve().parents[1]
    exe=root/".research-venv"/"Scripts"/"python.exe"
    try:
        p=subprocess.run([str(exe),str(root/"backend"/"quant_worker.py")],input=json.dumps(samples),capture_output=True,text=True,timeout=90,check=True)
        return json.loads(p.stdout)
    except Exception as e:
        return {"status":"unavailable","error":type(e).__name__,"mode":"research_only"}
