# Security

- No real identifiers: agent names, folders, links and content are synthetic; `tests/privacy_scan.py` fails on drive links and object ids, email addresses, bot tokens, chat ids, live-bus message ids and secret assignments. Each check is proven by `--self-test`. Personal and private-project terms are checked against a list kept outside the repository (environment variable `PRIVACY_DENYLIST`); it is not published even in hashed form, because short words are recoverable from hashes.
- No network: the demonstrations replace `socket.connect` and record attempts; CI fails if any occur.
- No dependencies at runtime: Python standard library only. CI installs `detect-secrets` for the secret scan; every CI action is pinned to a full commit SHA.
- The owner key in `demo/run_demos.py` is a hash of a public string, used only to make the demonstrations deterministic. It protects nothing.
- Please report issues to the repository owner. This is a portfolio reference, not a maintained product.
