def main() -> None:
    raise SystemExit(
        "Administrator accounts are configured with ADMIN_EMAIL and ADMIN_PASSWORD "
        "in the private backend .env file; there is no database admin account to create."
    )


if __name__ == "__main__":
    main()
