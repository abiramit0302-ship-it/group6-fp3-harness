"""List the model IDs your key can use, so you can pick one for configs/models.yaml.

  python3 scripts/list_models.py --provider groq
  python3 scripts/list_models.py --provider gemini
"""
import argparse
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.env import load_env  # noqa: E402
from silenthandoff.llm import load_model_registry  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--provider", required=True, help="short name in configs/models.yaml, e.g. groq or gemini")
    p.add_argument("--filter", default="", help="only show IDs containing this text")
    a = p.parse_args()

    load_env()
    cfg = load_model_registry()[a.provider]
    key = os.environ.get(cfg["api_key_env"], "")
    if not key:
        sys.exit(f"{cfg['api_key_env']} is not set in .env")
    r = requests.get(cfg["base_url"].rstrip("/") + "/models",
                     headers={"Authorization": f"Bearer {key}"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"HTTP {r.status_code}: {r.text[:300]}")
    ids = sorted(m["id"] for m in r.json().get("data", []))
    ids = [i for i in ids if a.filter.lower() in i.lower()]
    print(f"{len(ids)} models available for '{a.provider}':")
    for i in ids:
        print("  " + i.removeprefix("models/"))


if __name__ == "__main__":
    main()
