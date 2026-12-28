#!/usr/bin/env python3
"""
Atualiza data/weeks/wNN.json do aws-security-tracker a partir do feed
"What's New" da AWS (Recent Announcements).

Uso:
  python3 scripts/update_week.py                  # última semana completa (Seg-Dom)
  python3 scripts/update_week.py 2026-10-26       # semana que começa nessa segunda

Formato gerado (igual ao da W43): lista de objetos
  {"d": "AAAA-MM-DD", "t": titulo, "u": link, "p": pilar, "s": slug, "x": trecho}
Pilares: identity, data, posture, network, ai, threat.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEED_URL = "https://aws.amazon.com/about-aws/whats-new/recent/feed/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "weeks")

# Ordem importa: a primeira regra que casar define o pilar.
PILLAR_RULES = [
    ("ai", r"bedrock|sagemaker|agentcore|\bai\b|genai|generative|guardrail|claude|gpt|grok|llm|model|mcp|q developer|quick|trainium|neuron|torchneuron"),
    ("threat", r"guardduty|inspector|continuum|security hub|detective|vulnerab|threat|malware|firewall|waf|shield|incident|forensic"),
    ("identity", r"iam|identity|cognito|sso|credential|authenticat|oauth|access analyzer|permission|federat"),
    ("network", r"network|vpc|direct connect|transit gateway|cloud wan|route 53|nat\b|privatelink|interconnect|load balancer"),
    ("data", r"\bs3\b|kms|macie|backup|encrypt|glue|aurora|rds|dynamodb|redshift|clean rooms|lake|catalog|key management|opensearch"),
]
DEFAULT_PILLAR = "posture"


def week_window(start_arg=None):
    """Retorna (segunda, domingo). Sem argumento: última semana completa."""
    if start_arg:
        start = dt.date.fromisoformat(start_arg)
    else:
        today = dt.date.today()
        this_monday = today - dt.timedelta(days=today.weekday())
        start = this_monday - dt.timedelta(days=7)
    if start.weekday() != 0:
        raise SystemExit("A data inicial precisa ser uma segunda-feira.")
    return start, start + dt.timedelta(days=6)


def week_number(monday):
    return monday.isocalendar()[1]


def fetch_items():
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "aws-security-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        root = ET.fromstring(resp.read())
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        desc = re.sub(r"<[^>]+>", "", it.findtext("description") or "").strip()
        pub = it.findtext("pubDate")
        if not (title and link and pub):
            continue
        when = parsedate_to_datetime(pub).astimezone(dt.timezone.utc).date()
        items.append({"date": when, "title": title, "link": link, "desc": desc})
    return items


def classify(text):
    low = text.lower()
    for pillar, pattern in PILLAR_RULES:
        if re.search(pattern, low):
            return pillar
    return DEFAULT_PILLAR


def slugify_service(title):
    m = re.search(r"(?:Amazon|AWS)\s+([A-Za-z0-9\-]+)", title)
    return (m.group(1) if m else "aws").lower()


def excerpt(text, limit=200):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def main():
    monday, sunday = week_window(sys.argv[1] if len(sys.argv) > 1 else None)
    wk = week_number(monday)
    print(f"Semana W{wk:02d}: {monday} a {sunday}")

    rows = []
    for it in fetch_items():
        if not (monday <= it["date"] <= sunday):
            continue
        rows.append({
            "d": it["date"].isoformat(),
            "t": it["title"],
            "u": it["link"],
            "p": classify(it["title"] + " " + it["desc"]),
            "s": slugify_service(it["title"]),
            "x": excerpt(it["desc"]),
        })
    rows.sort(key=lambda r: r["d"], reverse=True)

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"w{wk:02d}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(rows)} lançamentos gravados em {out}")
    if not rows:
        raise SystemExit("Nenhum lançamento encontrado nessa janela. Confira a data.")


if __name__ == "__main__":
    main()
