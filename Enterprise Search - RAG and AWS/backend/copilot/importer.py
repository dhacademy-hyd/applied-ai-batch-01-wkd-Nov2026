"""Recreate a verified subset from the small bundle, upstream Git, or raw GitHub files."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
from zipfile import ZipFile

from .config import DATA, atomic_text, read_json


def render(value):
    if isinstance(value, list):
        return "\n\n".join(render(v) for v in value)
    if isinstance(value, dict):
        return "\n".join(f"{key}: {render(v)}" for key, v in value.items())
    return str(value) if value is not None else ""


def import_subset(source=None, remote=False):
    selection = read_json(DATA / "selection.json")
    repo = selection["repository"]
    commit = selection["commit"]
    bundle = DATA / "upstream-subset.zip"

    def fetch(path, expected):
        if remote:
            with urlopen(
                f"https://raw.githubusercontent.com/{repo}/{commit}/{quote(path)}",
                timeout=90,
            ) as response:
                raw = response.read()
        elif source:
            raw = (Path(source) / path).read_bytes()
        else:
            with ZipFile(bundle) as archive:
                raw = archive.read(path)
        # Upstream Git blobs use LF. Local Windows checkouts may use CRLF.
        raw = raw.replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"Content differs from pinned commit: {path}")
        return raw

    all_q = {
        q["question_id"]: q
        for q in map(
            json.loads,
            fetch("questions.jsonl", selection["questions_sha256"]).splitlines(),
        )
    }
    selected = [all_q[qid] for qid in selection["question_ids"]]
    corpus = []
    for entry in selection["documents"]:
        path = entry["path"]
        raw = json.loads(fetch(path, entry["sha256"]))
        if raw["dataset_doc_uuid"] != entry["id"]:
            raise ValueError(f"Wrong document UUID in {path}")
        dates = {
            k: v
            for k, v in raw.items()
            if k
            in {
                "updated_at",
                "created_at",
                "last_updated",
                "last_modified",
                "first_email_at",
                "last_email_at",
                "recorded_at",
                "merged_at",
                "last_activity_at",
            }
        }
        stamp = next(
            (
                dates[k]
                for k in (
                    "last_updated",
                    "last_modified",
                    "updated_at",
                    "last_email_at",
                    "recorded_at",
                    "created_at",
                )
                if dates.get(k)
            ),
            None,
        )
        link = next(
            (
                raw[k]
                for k in ("web_url", "permalink", "url", "source_url")
                if str(raw.get(k, "")).startswith(("https://", "http://"))
            ),
            None,
        )
        fields = [
            render(raw[name]) for name in raw["content_field_names"] if raw.get(name)
        ]
        corpus.append(
            dict(
                doc_id=entry["id"],
                title=raw[raw["title_field_name"]],
                text="\n\n".join(fields),
                source=path.split("/")[2],
                project=raw.get("project"),
                timestamp=stamp,
                timestamps=dates,
                source_url=link,
                path=path,
                original_location=raw.get("original_location"),
                record_url=f"https://github.com/{repo}/blob/{commit}/{quote(path)}",
            )
        )
    present = {d["doc_id"] for d in corpus if d["text"].strip()}
    required = {i for q in selected for i in q["expected_doc_ids"]}
    if not required <= present or len(present) != len(corpus):
        raise ValueError(f"Incomplete corpus: {required - present}")
    manifest = dict(
        **selection,
        required_evidence=sorted(required),
        distractors=sorted(present - required),
        document_count=len(corpus),
        question_count=len(selected),
    )
    for path, rows in [
        (DATA / "corpus/documents.jsonl", corpus),
        (DATA / "evaluation/questions.jsonl", selected),
    ]:
        atomic_text(
            path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        )
    atomic_text(DATA / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    print(
        f"Verified {len(selected)} questions, {len(required)} labeled documents and {len(present - required)} distractors."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--source", type=Path, help="Existing upstream Git checkout")
    inputs.add_argument(
        "--remote", action="store_true", help="Fetch the pinned raw files"
    )
    import_subset(**vars(parser.parse_args()))
