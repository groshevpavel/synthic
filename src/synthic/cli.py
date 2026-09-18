"""CLI interface for synthic"""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthic - Synthetic Data Generator")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    parser.parse_args()
    print("Synthic CLI. Use as library: from synthic import Generator")


if __name__ == "__main__":
    main()
