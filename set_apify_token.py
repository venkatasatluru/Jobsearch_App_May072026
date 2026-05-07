#!/usr/bin/env python3
import getpass

from job_app import CONFIG_PATH, set_saved_token


def main() -> None:
    token = getpass.getpass("Enter your Apify token: ").strip()
    if not token:
        raise SystemExit("No token entered. Nothing was saved.")
    set_saved_token(token)
    print(f"Saved Apify token to {CONFIG_PATH}")


if __name__ == "__main__":
    main()
