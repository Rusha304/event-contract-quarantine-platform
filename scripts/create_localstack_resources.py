try:
    from scripts.init_localstack import main
except ModuleNotFoundError:  # pragma: no cover - direct script execution path
    from init_localstack import main

if __name__ == "__main__":
    main()
