# Contributing

Contributions are welcome — whether it's bug fixes, UI improvements, documentation, or protocol support for additional FuryCube mice and firmware revisions.

## Development setup

```bash
git clone https://github.com/DimNih/FuryCube-G1-Linux.git
cd FuryCube-G1-Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run tests and linters before opening a pull request:

```bash
make test
make lint
```

## Architecture & guidelines

- Keep `src/furycube_g1/protocol/` **pure Python with zero I/O** so all packet encoding and parsing can be unit-tested without hardware.
- Place any new hardware constants or action tables in `protocol/tables.py`, packet builders in `protocol/packets.py`, and response parsers in `protocol/parsers.py`.
- **Never** redistribute vendor binaries (`.exe`, `.dll`, firmware `.rar`) or raw decompiler dumps. Only protocol facts and clean-room code belong in this repository.
- Follow the formatting and lint rules configured in `pyproject.toml` (`ruff`).

## Adding support for another FuryCube model or firmware

1. Capture the USB/HID descriptors with `furycube-g1 probe --all --raw`.
2. Open a **Hardware Report** issue or submit a PR with verified `SetFeature` / `GetFeature` round-trip tests in `tests/test_protocol.py`.
