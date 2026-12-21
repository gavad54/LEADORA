"""Run the explicit LEADORA lead-discovery scoring migration."""
from app.main import db
from app.lead_discovery_migration import apply_lead_discovery_migration


def main() -> None:
    with db() as connection:
        applied = apply_lead_discovery_migration(connection)
        versions = [
            row["version"]
            for row in connection.execute(
                "SELECT version FROM leadora_schema_migrations ORDER BY applied_at, version"
            ).fetchall()
        ]
    print({"applied_any": applied, "registered_migrations": versions})


if __name__ == "__main__":
    main()
