"""Extract forward-looking procurement statements from tender documents with an open LLM.

The model is only a *reader*: it must return verbatim quotes, which we verify are substrings of
the source text (drop anything that is not). Each surviving quote becomes a dated, typed event
that the rule engine treats like any other public signal:

  type ∈ separate_future_procurement | later_phase | contract_expiry | option_or_extension |
         framework_end | planned_investment | other
  expected (YYYY or YYYY-MM, if the text gives one), object (what will be bought)

Backend: any OpenAI-compatible endpoint (vLLM on CSC Mahti/Puhti/LUMI, or local Ollama).
  LLM_BASE_URL=http://localhost:8000/v1  LLM_MODEL=Qwen/Qwen2.5-72B-Instruct  uv run python src/llm_extract.py docs.parquet out.jsonl

A cheap multilingual keyword prefilter picks candidate passages first, so the LLM reads ~5% of text.
"""
from __future__ import annotations

import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

BASE = os.environ.get("LLM_BASE_URL", "http://localhost:8000/v1")
MODEL = os.environ.get("LLM_MODEL", "Qwen/Qwen2.5-72B-Instruct")
WORKERS = int(os.environ.get("LLM_WORKERS", "32"))
WIN = 900  # chars around a keyword hit

# words that mark talk about *later* purchases, in the main EU languages (fi, sv, en, de, fr, nl, es, it, pl, pt, et, da)
KW = re.compile("|".join([
    r"erillis\w* hankin", r"myöhemmin hankit", r"kilpailutetaan myöhemmin", r"seuraava\w* vaihe", r"\b2\. vaihe",
    r"sopimus päättyy", r"sopimuskausi päättyy", r"nykyinen sopimus", r"optio", r"jatkokau",
    r"separat upphandl", r"senare upphandl", r"etapp 2", r"avtalet löper ut", r"nuvarande avtal",
    r"separate(?:ly)? (?:procure|tender|contract)", r"will be (?:procured|tendered) (?:separately|later)",
    r"(?:phase|stage) (?:2|ii|two)\b", r"future (?:procurement|tender)", r"current contract (?:expires|ends)",
    r"existing contract", r"expir\w+ on", r"extension option", r"subsequent (?:procurement|tender)",
    r"gesondert (?:ausgeschrieben|vergeben)", r"spätere?n? (?:ausschreibung|vergabe)", r"bauabschnitt",
    r"vertrag läuft .{0,20}aus", r"derzeitige[rn]? vertrag", r"verlängerungsoption",
    r"fera l'objet d'une (?:consultation|procédure) (?:distincte|ultérieure)", r"ultérieurement", r"tranche optionnelle",
    r"marché actuel", r"arrive à échéance",
    r"afzonderlijk aanbesteed", r"later aanbesteed", r"huidige (?:contract|overeenkomst)",
    r"licitación (?:posterior|independiente)", r"contrato actual", r"fase (?:2|ii)\b",
    r"gara (?:successiva|separata)", r"contratto (?:attuale|in essere)", r"seconda fase",
    r"odrębn\w+ postępowani", r"kolejn\w+ etap", r"obecn\w+ umow",
    r"procedimento (?:posterior|autónomo)", r"contrato atual",
    r"eraldi hange", r"järgmine etapp", r"separat udbud", r"nuværende kontrakt",
    r"\b20(?:2[7-9]|3\d)\b",
]), re.I)

PROMPT = """You read excerpts from public tender documents. Find statements that reveal a FUTURE public purchase
by the same buyer that is NOT the purchase this document is about: things bought separately or later, later
phases, the end date of a current/previous contract, options or extensions that will run out, frameworks that
end, planned investments needing equipment or services.

Return JSON: {{"items": [{{"quote": "<verbatim text copied exactly from the excerpt, max 300 chars>",
"type": "separate_future_procurement|later_phase|contract_expiry|option_or_extension|framework_end|planned_investment|other",
"expected": "<YYYY or YYYY-MM if stated, else null>", "object": "<what will be bought, in English, max 12 words>",
"cpv": "<best-guess 8-digit CPV code for that object>"}}]}}
Return {{"items": []}} if there is nothing. Never paraphrase inside "quote".

Excerpt:
\"\"\"{text}\"\"\""""


def passages(text: str, max_passages=6):
    out, last = [], -10 ** 9
    for m in KW.finditer(text or ""):
        if m.start() - last < WIN:
            continue
        a = max(0, m.start() - WIN // 2)
        out.append(text[a:a + WIN])
        last = m.start()
        if len(out) >= max_passages:
            break
    return out


def ask(text: str):
    body = {"model": MODEL, "temperature": 0, "max_tokens": 600,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": PROMPT.format(text=text)}]}
    r = requests.post(f"{BASE}/chat/completions", json=body, timeout=300)
    r.raise_for_status()
    s = r.json()["choices"][0]["message"]["content"]
    s = s[s.find("{"): s.rfind("}") + 1]
    try:
        return json.loads(s).get("items", [])
    except json.JSONDecodeError:
        return []


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def process(row):
    found = []
    for p in passages(row["text"]):
        try:
            items = ask(p)
        except Exception as e:  # noqa: BLE001
            found.append({"error": repr(e)[:200]})
            continue
        np_ = _norm(p)
        for it in items:
            q = it.get("quote") or ""
            if len(q) < 15 or _norm(q) not in np_:  # verbatim or it didn't happen
                continue
            found.append({**it, "verified": True})
    return [{"tender_id": row.get("tender_id"), "notice_ref": row.get("notice_ref"),
             "document_id": row.get("document_id"), "filename": row.get("filename"), **f} for f in found]


def main():
    src, dst = sys.argv[1], sys.argv[2]
    df = pd.read_parquet(src, columns=["tender_id", "notice_ref", "document_id", "filename", "text"])
    df = df[df.text.fillna("").str.len() > 200]
    df = df[df.text.str.contains(KW)]
    print(f"{len(df):,} documents with candidate passages", flush=True)
    # SHARD="i/n" splits documents by id across n jobs; each shard writes <dst stem>.s<i>.jsonl.
    # Documents already present in dst or any shard file are skipped, so runs are resumable.
    import glob
    done = set()
    for f in glob.glob(dst) + glob.glob(dst.replace(".jsonl", ".s*.jsonl")):
        done |= {json.loads(l).get("document_id") for l in open(f, encoding="utf-8") if l.strip()}
    shard = os.environ.get("SHARD")
    if shard:
        i, n = map(int, shard.split("/"))
        df = df[df.document_id % n == i]
        dst = dst.replace(".jsonl", f".s{i}.jsonl")
    import uuid
    df["tender_id"] = df["tender_id"].map(lambda v: str(uuid.UUID(bytes=v)) if isinstance(v, (bytes, bytearray)) else str(v))
    rows = [r for r in df.to_dict("records") if r.get("document_id") not in done]
    print(f"{len(rows):,} documents to do in this run -> {dst}", flush=True)
    with open(dst, "a", encoding="utf-8") as out, ThreadPoolExecutor(WORKERS) as ex:
        for i, res in enumerate(ex.map(process, rows), 1):
            for x in res or [{"document_id": rows[i - 1].get("document_id"), "none": True}]:
                out.write(json.dumps(x, ensure_ascii=False) + "\n")
            if i % 200 == 0:
                out.flush()
                print(f"{i:,}/{len(rows):,}", flush=True)


if __name__ == "__main__":
    main()
