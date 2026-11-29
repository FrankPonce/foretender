"""Merge parsed months (eForms + R2.0.9) into data/ted/notices.parquet (+ text.parquet, lots.parquet).

Runs in DuckDB with a memory cap, so ~4M notices fit on a 16 GB laptop.

Buyer resolution (explicit, auditable):
  1. key = "<ISO3>|id:<national id>" when the notice carries one, else "<ISO3>|nm:<normalised name>"
  2. a name-only key is rewritten to an id key when, within the same country, exactly one id key was
     ever published under the same normalised name. Ambiguous names are left alone.
  Mapping saved to data/ted/buyer_resolution.csv.
"""
import os

import duckdb

ROOT = os.path.join(os.path.dirname(__file__), "..")
XD = os.path.join(ROOT, "data", "ted", "xml").replace("\\", "/")
OUT = os.path.join(ROOT, "data", "ted").replace("\\", "/")


def main():
    con = duckdb.connect()
    con.execute("SET memory_limit='" + os.environ.get('DUCK_MEM','5GB') + "'; SET threads=4; SET preserve_insertion_order=false;")
    tmp = os.path.join(ROOT, "data", "duck_tmp").replace("\\", "/")
    con.execute(f"SET temp_directory='{tmp}'")
    con.execute(f"""
      CREATE OR REPLACE TEMP VIEW raw AS
      SELECT *, CASE WHEN filename LIKE '%r2_notices%' THEN 'r2' ELSE 'eforms' END AS schema
      FROM read_parquet(['{XD}/notices_*.parquet', '{XD}/r2_notices_*.parquet'], union_by_name=true, filename=true)
    """)
    # light projection only: (country, key, normalised name) -> resolution map; never materialise all columns
    NM = "trim(regexp_replace(lower(strip_accents(coalesce(buyer_name,''))), '[^a-z0-9]+', ' ', 'g'))"
    con.execute(f"""
      CREATE OR REPLACE TEMP TABLE keys AS
      SELECT DISTINCT buyer_country, buyer_key, {NM} AS nm FROM raw WHERE buyer_key IS NOT NULL
    """)
    con.execute("""
      CREATE OR REPLACE TEMP TABLE res AS
      WITH ids AS (SELECT buyer_country, nm, list_distinct(list(buyer_key)) AS ks
                   FROM keys WHERE buyer_key LIKE '%|id:%' AND nm <> '' GROUP BY 1, 2)
      SELECT DISTINCT k.buyer_key AS "from", ids.ks[1] AS "to"
      FROM keys k JOIN ids USING (buyer_country, nm)
      WHERE k.buyer_key LIKE '%|nm:%' AND len(ids.ks) = 1
    """)
    con.execute(f"COPY res TO '{OUT}/buyer_resolution.csv' (HEADER)")
    nres = con.execute("SELECT count(*) FROM res").fetchone()[0]
    con.execute("CREATE OR REPLACE TEMP TABLE ef AS SELECT DISTINCT pub_no FROM raw WHERE schema = 'eforms'")
    # eForms wins when the same publication exists in both schemas (transition months)
    final = """FROM raw LEFT JOIN res ON raw.buyer_key = res."from"
               WHERE raw.schema = 'eforms' OR raw.pub_no NOT IN (SELECT pub_no FROM ef)"""
    con.execute(f"""COPY (SELECT raw.* EXCLUDE (description, filename, buyer_key),
                          coalesce(res."to", raw.buyer_key) AS buyer_key {final})
                   TO '{OUT}/notices.parquet' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 200000)""")
    con.execute(f"""COPY (SELECT pub_no, title, description {final})
                   TO '{OUT}/text.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    print(f"buyer names resolved to id keys: {nres:,}")
    q = f"read_parquet('{OUT}/notices.parquet')"
    print(con.execute(f"SELECT schema, form_type, count(*) n FROM {q} GROUP BY ALL ORDER BY 1, 3 DESC").df().to_string())
    print(con.execute(f"SELECT min(pub_date), max(pub_date), count(*), count(DISTINCT buyer_key) FROM {q}").df().to_string())

if __name__ == "__main__":
    main()
