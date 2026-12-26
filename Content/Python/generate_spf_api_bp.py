"""CLI / Editor wrapper: generate `/Game/SPF/Core/BFL_SpfApi` with all 11 standard SPF function graphs."""

from __future__ import annotations

from spf_toolkit import scaffolds


def main() -> None:
    scaffolds.generate_spf_api_bp(silent=True)


if __name__ == "__main__":
    main()
