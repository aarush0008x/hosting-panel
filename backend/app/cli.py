"""Administrative CLI for seeding RBAC and bootstrapping a Platform Owner account."""

import argparse
from datetime import datetime, timezone
import getpass
import sys

from app.core.security import hash_password
from app.db.seed import seed_rbac
from app.db.session import SessionLocal
from app.models.organization import OrganizationMember
from app.repositories.phase1 import OrganizationRepository, RbacRepository, UserRepository


def cmd_seed() -> int:
    with SessionLocal() as db:
        seed_rbac(db)
    print("RBAC permissions and system roles seeded successfully.")
    return 0


def cmd_create_owner(args: argparse.Namespace) -> int:
    password = args.password or getpass.getpass("Platform Owner Password (min 10 chars): ")
    if len(password) < 10:
        print("Error: password must be at least 10 characters.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        seed_rbac(db)
        users = UserRepository(db)
        orgs = OrganizationRepository(db)
        rbac = RbacRepository(db)

        if users.get_by_email(args.email) is not None:
            print(f"Error: user '{args.email}' already exists.", file=sys.stderr)
            return 1

        owner_role = rbac.get_role_by_slug("platform_owner")
        if owner_role is None:
            print("Error: platform_owner role missing.", file=sys.stderr)
            return 1

        user = users.create(
            email=args.email,
            full_name=args.name,
            password_hash=hash_password(password),
            email_verified=True,
        )
        user.email_verified_at = datetime.now(timezone.utc)

        org = orgs.create(
            name=args.org,
            slug="platform-admin",
            account_type="platform",
            owner_user_id=user.id,
        )
        db.add(
            OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role_id=owner_role.id,
                is_default=True,
                joined_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        print(f"Platform Owner '{user.email}' created for organization '{org.name}'.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Control Plane Management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed", help="Seed canonical RBAC roles and permissions")

    owner_parser = sub.add_parser("create-owner", help="Create the initial Platform Owner account")
    owner_parser.add_argument("--email", required=True)
    owner_parser.add_argument("--name", required=True)
    owner_parser.add_argument("--org", default="Platform Operations")
    owner_parser.add_argument("--password", default=None)

    args = parser.parse_args()
    if args.command == "seed":
        return cmd_seed()
    if args.command == "create-owner":
        return cmd_create_owner(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
