"""Create (or update) a Hugging Face Space and upload this project to it.

    export HF_TOKEN=hf_...            # a write token from huggingface.co/settings/tokens
    python scripts/deploy_space.py --user your-username --space marzouk

The Space is created as a Docker Space, the application tree is uploaded, and the Space card in
deploy/huggingface/README.md becomes the Space's README. Prints the public URL at the end.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORE = [".git/*", ".venv/*", "**/__pycache__/*", "*.pyc", "data/marzouk.db*",
          "data/.secret", "tests/*", "docs/*", "bench.json", ".pytest_cache/*",
          "deploy/*", "scripts/deploy_space.py"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", required=True, help="Hugging Face username or organisation")
    parser.add_argument("--space", default="marzouk", help="Space name (default: marzouk)")
    parser.add_argument("--private", action="store_true", help="Create the Space as private")
    args = parser.parse_args()

    token = os.environ.get("HF_TOKEN")
    if not token:
        print("HF_TOKEN is not set. Create a write token at "
              "https://huggingface.co/settings/tokens and export it first.", file=sys.stderr)
        return 2

    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("huggingface_hub is not installed: pip install huggingface_hub", file=sys.stderr)
        return 2

    api = HfApi(token=token)
    repo_id = f"{args.user}/{args.space}"
    url = api.create_repo(repo_id=repo_id, repo_type="space", space_sdk="docker",
                          private=args.private, exist_ok=True)
    print(f"space ready: {url}")

    api.upload_folder(
        repo_id=repo_id,
        repo_type="space",
        folder_path=str(ROOT),
        ignore_patterns=IGNORE,
        commit_message="Deploy Marzouk storefront",
    )
    api.upload_file(
        path_or_fileobj=str(ROOT / "deploy" / "huggingface" / "README.md"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="space",
        commit_message="Space card",
    )
    print(f"uploaded. The Space builds automatically: {url}")
    print(f"Public URL once the build finishes: https://{args.user}-{args.space}.hf.space")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
