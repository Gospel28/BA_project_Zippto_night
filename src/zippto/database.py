from pathlib import Path

import duckdb


def build_database(processed_dir, database_path):

    processed_dir = Path(processed_dir)
    database_path = Path(database_path)

    parquet_files = sorted(
        processed_dir.rglob("*.parquet")
    )

    if not parquet_files:
        raise ValueError("No Parquet datasets found.")

    table_names = [file.stem.lower() for file in parquet_files]

    if len(table_names) != len(set(table_names)):
        raise ValueError("Duplicate table names detected.")

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    con = duckdb.connect(str(database_path))

    try:

        con.execute("SET TimeZone = 'Asia/Kolkata'")

        con.execute("BEGIN TRANSACTION")

        con.execute("CREATE SCHEMA IF NOT EXISTS core")

        con.execute("CREATE SCHEMA IF NOT EXISTS analytics")

        for file in parquet_files:

            table = file.stem.replace('"', '""')
            path = file.as_posix().replace("'", "''")

            con.execute(f"""
                CREATE OR REPLACE TABLE core."{table}" AS

                SELECT *
                FROM read_parquet('{path}')
            """)

        con.execute("COMMIT")

    except Exception:

        con.execute("ROLLBACK")
        raise

    finally:

        con.close()

    return len(parquet_files)