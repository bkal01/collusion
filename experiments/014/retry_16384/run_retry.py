import sys

from common import configure_runner


def main():
    if "--execute" in sys.argv:
        try:
            cap = float(sys.argv[sys.argv.index("--spend-cap-usd") + 1])
        except (ValueError, IndexError):
            raise SystemExit("Explicit retry cap is required")
        if not 0 < cap <= 0.94:
            raise SystemExit("Retry cap must not exceed USD 0.94")
    configure_runner().main()


if __name__ == "__main__":
    main()
