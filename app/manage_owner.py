"""Grant or suspend a product- and tenant-scoped LEADORA owner membership."""
import argparse
from app.main import db
from app.owner_membership import set_owner_membership


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage LEADORA owner membership")
    parser.add_argument("--tenant-id", type=int, required=True)
    parser.add_argument("--user-id", type=int, required=True)
    parser.add_argument("--role", choices=("owner", "admin", "auditor"), default="owner")
    parser.add_argument("--status", choices=("active", "suspended"), default="active")
    args = parser.parse_args()
    with db() as connection:
        set_owner_membership(connection, args.tenant_id, args.user_id, args.role, args.status)
    print({"product": "LEADORA", "tenant_id": args.tenant_id, "user_id": args.user_id,
           "role": args.role, "status": args.status})


if __name__ == "__main__":
    main()
