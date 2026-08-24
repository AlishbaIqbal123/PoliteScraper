"""Persist structured records. JSON for downstream tools (e.g. a RAG
ingestion script), CSV for quick human/Excel inspection."""

import csv
import json
import os

from models import Book


def save_json(books: list[Book], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([b.to_dict() for b in books], f, indent=2, ensure_ascii=False)


def save_jsonl(books: list[Book], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for b in books:
            f.write(json.dumps(b.to_dict(), ensure_ascii=False) + "\n")


def save_csv(books: list[Book], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not books:
        return
    fieldnames = list(books[0].to_dict().keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for b in books:
            writer.writerow(b.to_dict())
