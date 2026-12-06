"""V284 预检：模型速度。中位数 <15 tok/s 则不启动（纪律 116）。"""
import json
import statistics
import sys
import urllib.request

MODEL = "qwen2.5:7b"
vals = []
for i in range(3):
    body = json.dumps({
        "model": MODEL,
        "prompt": "Count from 1 to 120, comma separated, nothing else.",
        "stream": False,
        "options": {"num_predict": 220, "temperature": 0},
    }).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as fh:
        d = json.load(fh)
    ec = int(d.get("eval_count") or 0)
    ed = float(d.get("eval_duration") or 0) / 1e9
    vals.append(round(ec / ed, 2) if ed > 0 else 0.0)
med = statistics.median(vals)
print(f"samples={vals} median={med}")
sys.exit(0 if med >= 15 else 1)
