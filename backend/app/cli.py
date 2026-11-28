import argparse
import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import User


async def create_admin(
    *,
    email: str,
    display_name: str,
    password: str,
) -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    normalized_email = email.strip().lower()
    try:
        async with sessionmaker() as session:
            admin_exists = await session.scalar(
                select(User.id).where(User.role == "admin").limit(1)
            )
            if admin_exists is not None:
                raise RuntimeError("An administrator already exists")
            existing = await session.scalar(
                select(User).where(User.email == normalized_email)
            )
            if existing is not None:
                raise RuntimeError(
                    "The email belongs to a non-admin user; refusing to elevate it"
                )
            session.add(
                User(
                    email=normalized_email,
                    display_name=display_name.strip(),
                    password_hash=hash_password(password),
                    role="admin",
                    status="active",
                )
            )
            await session.commit()
    finally:
        await engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="XIAOWEI administration CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "create-admin",
        help="Create the first administrator",
    )
    create.add_argument("--email", required=True)
    create.add_argument("--display-name", required=True)
    create.add_argument("--password", required=True)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "create-admin":
        asyncio.run(
            create_admin(
                email=args.email,
                display_name=args.display_name,
                password=args.password,
            )
        )


if __name__ == "__main__":
    main()
