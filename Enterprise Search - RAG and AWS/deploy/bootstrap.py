import json
import sys
import os
import boto3
import psycopg
from psycopg import sql

client = boto3.client("secretsmanager", region_name=os.environ["AWS_REGION"])
master = json.loads(client.get_secret_value(SecretId=sys.argv[1])["SecretString"])
password = client.get_secret_value(SecretId=os.environ["COPILOT_DB_SECRET"])[
    "SecretString"
]
with psycopg.connect(
    host=os.environ["PGHOST"],
    dbname="copilot",
    user=master["username"],
    password=master["password"],
    sslmode="verify-full",
    sslrootcert="/opt/copilot/rds-ca.pem",
) as db:
    db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='search_app'").fetchone():
        db.execute(
            sql.SQL("CREATE ROLE search_app LOGIN PASSWORD {}").format(
                sql.Literal(password)
            )
        )
    db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    db.execute("CREATE SCHEMA IF NOT EXISTS search_app")
    db.execute("GRANT CREATE, USAGE ON SCHEMA search_app TO search_app")
    db.execute(
        "ALTER ROLE search_app IN DATABASE copilot SET search_path=search_app,public"
    )
    print(
        "pgvector",
        db.execute(
            "SELECT extversion FROM pg_extension WHERE extname='vector'"
        ).fetchone()[0],
    )
