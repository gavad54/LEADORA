"""Run the explicit LEADORA owner-center schema migration."""
from app.main import db
from app.owner_center_migration import apply_owner_center_migration


def main() -> None:
    with db() as connection:
        applied = apply_owner_center_migration(connection)
    print({"migration": "20261204_owner_center_v1", "applied": applied})


if __name__ == "__main__":
    main()
