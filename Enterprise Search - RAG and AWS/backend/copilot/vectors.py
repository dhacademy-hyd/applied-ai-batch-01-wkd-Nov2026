"""Exact cosine distance for the small teaching corpus."""

import os
import json
from functools import lru_cache
import numpy as np
from . import config as c

PG = bool(os.getenv("COPILOT_DB_SECRET") or os.getenv("COPILOT_DATABASE_URL"))
STORE = "PostgreSQL + pgvector" if PG else "Local cosine"


def namespace():
    return (
        c.PROVIDER
        + "/"
        + c.EMBED_ID
        + "/"
        + str(
            c.INDEX.relative_to(c.RUNTIME)
            if c.INDEX.is_relative_to(c.RUNTIME)
            else c.INDEX.name
        )
    )


@lru_cache
def password():
    import boto3

    return boto3.client(
        "secretsmanager", region_name=os.environ["AWS_REGION"]
    ).get_secret_value(SecretId=os.environ["COPILOT_DB_SECRET"])["SecretString"]


def connect():
    import psycopg

    if os.getenv("COPILOT_DB_SECRET"):
        return psycopg.connect(
            host=os.environ["PGHOST"],
            dbname="copilot",
            user="search_app",
            password=password(),
            sslmode="verify-full",
            sslrootcert="/opt/copilot/rds-ca.pem",
            connect_timeout=10,
        )
    return psycopg.connect(os.environ["COPILOT_DATABASE_URL"])


def local():
    return c.read_json(c.INDEX / "vectors.json")


def existing():
    if not PG:
        return set(local()) if (c.INDEX / "vectors.json").exists() else set()
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS chunks (space text, id text, body text NOT NULL, source text, project text, embedding vector NOT NULL, PRIMARY KEY(space,id))"
        )
        return {
            r[0]
            for r in db.execute("SELECT id FROM chunks WHERE space=%s", (namespace(),))
        }


def sync(rows, new, obsolete):
    if not PG:
        vectors = local() if (c.INDEX / "vectors.json").exists() else {}
        vectors.update(new)
        c.atomic_text(
            c.INDEX / "vectors.json",
            json.dumps({r["id"]: vectors[r["id"]] for r in rows}),
        )
        return
    space = namespace()
    with connect() as db, db.cursor() as cur:
        cur.execute(
            "DELETE FROM chunks WHERE space=%s AND id=ANY(%s)", (space, obsolete)
        )
        cur.executemany(
            "INSERT INTO chunks VALUES (%s,%s,%s,%s,%s,%s::vector)",
            [
                (
                    space,
                    r["id"],
                    r["text"],
                    r["source"],
                    r["project"],
                    json.dumps(new[r["id"]]),
                )
                for r in rows
                if r["id"] in new
            ],
        )
        cur.executemany(
            "UPDATE chunks SET source=%s, project=%s WHERE space=%s AND id=%s AND (source,project) IS DISTINCT FROM (%s,%s)",
            [
                (r["source"], r["project"], space, r["id"], r["source"], r["project"])
                for r in rows
                if r["id"] not in new
            ],
        )
        if cur.execute(
            "SELECT count(*) FROM chunks WHERE space=%s", (space,)
        ).fetchone()[0] != len(rows):
            raise RuntimeError("Incomplete vector sync")


def nearest(vector, by_id, pool, source, project):
    if PG:
        with connect() as db:
            result = db.execute(
                """SELECT id, embedding <=> %s::vector AS distance FROM chunks WHERE space=%s
            AND (%s::text IS NULL OR source=%s) AND (%s::text IS NULL OR project=%s)
            ORDER BY distance, id LIMIT %s""",
                (
                    json.dumps(vector),
                    namespace(),
                    source or None,
                    source or None,
                    project or None,
                    project or None,
                    pool,
                ),
            )
            return [dict(id=i, distance=d) for i, d in result]
    vectors = local()
    ids = sorted(by_id)
    mat = np.asarray([vectors[i] for i in ids], dtype=float)
    sim = (mat @ vector) / np.maximum(
        1e-15, np.linalg.norm(mat, axis=1) * np.linalg.norm(vector)
    )
    return [
        dict(id=ids[i], distance=float(1 - sim[i]))
        for i in np.argsort(-sim, kind="stable")[:pool]
    ]
