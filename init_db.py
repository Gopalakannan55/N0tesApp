# init_db.py
import os
import psycopg2
from psycopg2 import sql

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("Please set DATABASE_URL env var before running init_db.py")

conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor()
with open("schema.sql", "r", encoding="utf-8") as f:
    cur.execute(f.read())
conn.commit()
cur.close()
conn.close()
print("Database initialized.")
