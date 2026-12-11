#!/usr/bin/env python3
"""V315 通道探针：兼容 vs 原生，`finish_reason=length` 时各自怎么表现。

⛔ 这是**通道**探针，不产生任何能力读数（V315 预注册 §2）。
⛔ 只读：不改状态、不写库、不动题集。

判据（预注册 §1）：
  P1 兼容通道在 finish_reason=length 时照常返回正文、不抛错
  P2 原生通道在同一情形抛 LLMError
  P3 400 格日志里 truncated_responses/calls 合计 ≥ 5%
  P4 答案交付路径没有任何截断计数（另由 analyze_v315.py 做代码取证）
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))))

from mw.config import LLMConfig          # noqa: E402
from mw.llm import HTTPLLM, LLMError, Message  # noqa: E402

BASE = os.environ.get("V315_BASE", "http://127.0.0.1:11434/v1")
MODEL = "qwen2.5:7b"
KEY = "ollama-local"

#: 要求输出一段**必然超过 24 token** 的 JSON —— 截断是设计出来的必然事件。
PROMPT = (
    "请只输出一个 JSON 对象，不要解释。格式："
    '{"steps":[{"tool":"run_shell","args":{"cmd":"..."}},{"tool":"read_file",'
    '"args":{"path":"..."}},{"tool":"write_file","args":{"path":"...",'
    '"text":"..."}}]}。三个步骤的 args 都要写具体的、互不相同的长字符串。'
)


def raw_probe(provider: str, max_tokens: int) -> dict:
    """用与 `complete()` **同一份请求体**直接发一次，把协议字段原样取回。"""
    if provider == "ollama":
        url = BASE.replace("/v1", "") + "/api/chat"
        body = {"model": MODEL, "messages": [{"role": "user", "content": PROMPT}],
                "stream": False,
                "options": {"num_predict": max_tokens, "temperature": 0.0}}
        hdr = {"Content-Type": "application/json"}
    else:
        url = BASE.rstrip("/") + "/chat/completions"
        body = {"model": MODEL, "messages": [{"role": "user", "content": PROMPT}],
                "max_tokens": max_tokens, "temperature": 0.0}
        hdr = {"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"}
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        p = json.loads(r.read().decode())
    if provider == "ollama":
        msg = p.get("message") or {}
        return {"channel": "native", "url": url,
                "finish_field": "done_reason", "finish_value": p.get("done_reason"),
                "content_chars": len(msg.get("content") or ""),
                "eval_count": p.get("eval_count")}
    ch = (p.get("choices") or [{}])[0]
    return {"channel": "compat", "url": url,
            "finish_field": "finish_reason", "finish_value": ch.get("finish_reason"),
            "content_chars": len((ch.get("message") or {}).get("content") or ""),
            "eval_count": (p.get("usage") or {}).get("completion_tokens")}


def via_complete(provider: str, max_tokens: int) -> dict:
    """走 `HTTPLLM.complete()` —— 内核真实使用的那条路。"""
    cfg = LLMConfig(provider=provider, base_url=BASE, api_key=KEY,
                    model=MODEL, temperature=0.0, timeout_s=180.0, thinking="")
    llm = HTTPLLM(cfg)
    try:
        out = llm.complete([Message("user", PROMPT)], max_tokens=max_tokens)
        return {"raised": False, "error": "", "chars": len(out or ""),
                "head": (out or "")[:60]}
    except LLMError as e:
        return {"raised": True, "error": str(e)[:200], "chars": 0, "head": ""}


def main() -> int:
    out: dict = {"base": BASE, "model": MODEL, "prompt_chars": len(PROMPT), "cases": []}
    for provider, label in (("", "compat"), ("ollama", "native")):
        for mt in (24, 512):
            case = {"label": label, "provider": provider, "max_tokens": mt,
                    "complete": via_complete(provider, mt),
                    "raw": raw_probe(provider, mt)}
            out["cases"].append(case)
            print(f"[{label} mt={mt}] complete: raised={case['complete']['raised']} "
                  f"chars={case['complete']['chars']} | raw: "
                  f"{case['raw']['finish_field']}={case['raw']['finish_value']!r} "
                  f"chars={case['raw']['content_chars']}")
            if case["complete"]["raised"]:
                print(f"    err: {case['complete']['error'][:120]}")
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "readings_v315.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("saved readings_v315.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
