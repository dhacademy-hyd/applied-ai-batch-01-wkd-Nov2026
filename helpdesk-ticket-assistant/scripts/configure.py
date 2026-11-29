"""Validate the existing .env without prompts, writes, or provider requests."""

import argparse

from pydantic import ValidationError

from app.config import Settings


def main():
    parser = argparse.ArgumentParser(
        description="Check .env configuration. Edit .env directly to change settings."
    )
    parser.add_argument(
        "--mode", choices=("mock", "live"), help="Optional expected mode; does not change .env"
    )
    args = parser.parse_args()
    try:
        settings = Settings()
        settings.check_credentials()
    except ValidationError:
        parser.exit(1, "Invalid configuration. Check APP_MODE and numeric settings in .env.\n")
    except RuntimeError as exc:
        parser.exit(1, f"{exc}\n")
    if args.mode and settings.app_mode != args.mode:
        parser.exit(1, f"Set APP_MODE={args.mode} in .env, save it, and rerun this check.\n")
    print(f"Configuration valid. Mode: {settings.app_mode}. No provider requests made.")


if __name__ == "__main__":
    main()
