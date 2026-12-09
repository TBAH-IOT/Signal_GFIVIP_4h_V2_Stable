"""Verify handover contents with Python's standard library, without network access."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    checks = json.loads((HERE / 'release_checksums.json').read_text(encoding='utf-8'))
    failures = []
    for name, expected in checks['files'].items():
        path = HERE / name
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != expected:
            failures.append(name)
    if failures:
        raise SystemExit('Missing or changed release files: ' + ', '.join(failures))
    print(f"Verified {len(checks['files'])} release files (SHA256).")


if __name__ == '__main__':
    main()
