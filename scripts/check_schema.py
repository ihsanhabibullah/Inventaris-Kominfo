
from sqlalchemy import inspect

from app import create_app
from app.extensions import db
import app.models

app = create_app()

with app.app_context():
    inspector = inspect(db.engine)

    model_tables = set(db.metadata.tables.keys())
    database_tables = set(inspector.get_table_names())

    print("=" * 60)
    print("VALIDASI MODEL VS DATABASE")
    print("=" * 60)

    missing_tables = model_tables - database_tables
    extra_tables = database_tables - model_tables

    if missing_tables:
        print("\nTabel yang belum tersedia di database:")
        for table in sorted(missing_tables):
            print(f"  [ERROR] {table}")

    if extra_tables:
        print("\nTabel database yang belum dipetakan:")
        for table in sorted(extra_tables):
            print(f"  [INFO] {table}")

    for table in sorted(model_tables & database_tables):
        model_columns = set(
            db.metadata.tables[table].columns.keys()
        )

        database_columns = {
            column["name"]
            for column in inspector.get_columns(table)
        }

        missing_in_database = model_columns - database_columns
        missing_in_model = database_columns - model_columns

        print(f"\nTabel: {table}")

        if not missing_in_database and not missing_in_model:
            print("  [OK] Nama seluruh kolom sesuai.")
        else:
            for column in sorted(missing_in_database):
                print(f"  [ERROR] Kolom model tidak ada di DB: {column}")

            for column in sorted(missing_in_model):
                print(f"  [WARNING] Kolom DB belum ada di model: {column}")

    print("\nPemeriksaan selesai.")
