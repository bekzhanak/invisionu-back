from __future__ import annotations

import argparse

from app.core.database import SessionLocal
from app.services.auth_service import AuthServiceError, create_admissions_user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admissions user for local development.")
    parser.add_argument("--email", required=True, help="Admissions user email.")
    parser.add_argument("--password", required=True, help="Admissions user password.")
    args = parser.parse_args()

    with SessionLocal() as session:
        try:
            user = create_admissions_user(session, email=args.email, password=args.password)
        except AuthServiceError as exc:
            raise SystemExit(exc.detail) from exc

    print(f"Created admissions user {user.email} with id {user.id}.")


if __name__ == "__main__":
    main()
