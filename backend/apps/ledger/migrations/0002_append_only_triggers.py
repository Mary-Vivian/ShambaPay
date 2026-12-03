"""Database-level guard: on PostgreSQL, UPDATE or DELETE on the append-only tables
raises an error even if someone bypasses the Django models (raw SQL, admin shell)."""

from django.db import migrations

TABLES = ["ledger_entries", "audit_logs", "delivery_adjustments", "price_list"]

FUNCTION = """
CREATE OR REPLACE FUNCTION shambapay_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION '%% is append-only: %% is not allowed', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;
"""


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(FUNCTION)
    for table in TABLES:
        schema_editor.execute(
            f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION shambapay_append_only();"
        )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TABLES:
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {table}_append_only ON {table};")
    schema_editor.execute("DROP FUNCTION IF EXISTS shambapay_append_only();")


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0001_initial"),
        ("accounts", "0001_initial"),
        ("deliveries", "0001_initial"),
        ("pricing", "0001_initial"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
