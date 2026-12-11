"""Run the explicit LEADORA owner-center schema migration."""
from app.main import db
from app.owner_center_migration import apply_owner_center_migration


def main() -> None:
    with db() as connection:
        applied = apply_owner_center_migration(connection)
        versions = [
            row["version"]
            for row in connection.execute(
                "SELECT version FROM leadora_schema_migrations ORDER BY applied_at, version"
            ).fetchall()
        ]
    print({"applied_any": applied, "registered_migrations": versions})


if __name__ == "__main__":
    main()
