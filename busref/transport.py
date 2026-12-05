"""Append-only folder transport that stands in for a shared cloud drive.

Rules it enforces, because the real bus relies on them:
- a file is written once; writing an existing name fails (no overwrite, no edit);
- agents never move or delete files (there is no API for it here);
- a listing can lag behind a write (eventual consistency), modelled with `visible_after`.
Paths are bus://<folder>/<name>; folders are plain directories under one root.
"""
import hashlib
import os
from pathlib import Path

FOLDERS = ("inbox/alpha", "inbox/bravo", "inbox/charlie", "inbox/delta", "responses", "acks",
           "continuation", "sources/alpha", "sources/bravo", "sources/charlie", "sources/delta")
MAX_BYTES = 64 * 1024


class AlreadyExists(Exception):
    pass


class FolderTransport:
    def __init__(self, root, clock, listing_lag_minutes=None):
        self.root = Path(root)
        self.clock = clock
        self._visible_after = {}  # relative path -> datetime
        self._lag = dict(listing_lag_minutes or {})  # folder -> minutes every new file stays unlisted
        for f in FOLDERS:
            (self.root / f).mkdir(parents=True, exist_ok=True)

    def _p(self, folder: str, name: str) -> Path:
        if not isinstance(name, str) or "/" in name or "\\" in name or name.startswith(".") or folder not in FOLDERS:
            raise ValueError("invalid folder or file name")
        path = self.root / folder / name
        if path.is_symlink():
            raise ValueError("symbolic links are refused")
        return path

    def put(self, folder: str, name: str, data: bytes, delay_minutes: int = 0) -> str:
        """Create a new file; fail if the name exists. Returns the sha256 of the bytes."""
        path = self._p(folder, name)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
        delay_minutes = max(delay_minutes, self._lag.get(folder, 0))
        if delay_minutes:
            from datetime import timedelta
            self._visible_after[f"{folder}/{name}"] = self.clock.now() + timedelta(minutes=delay_minutes)
        return hashlib.sha256(data).hexdigest()

    def put_new(self, folder: str, name: str, data: bytes) -> str:
        try:
            return self.put(folder, name, data)
        except FileExistsError as e:
            raise AlreadyExists(f"{folder}/{name}") from e

    def exists(self, folder: str, name: str) -> bool:
        return self._p(folder, name).exists()

    def list(self, folder: str) -> list:
        names = []
        if folder not in FOLDERS:
            raise ValueError("invalid folder")
        for p in sorted((self.root / folder).iterdir()):
            va = self._visible_after.get(f"{folder}/{p.name}")
            if va is None or self.clock.now() >= va:
                names.append(p.name)
        return names

    def size(self, folder: str, name: str) -> int:
        return self._p(folder, name).stat().st_size

    def read(self, folder: str, name: str) -> bytes:
        return self._p(folder, name).read_bytes()

    def read_link(self, link: str) -> bytes:
        folder, name = split_link(link)
        return self.read(folder, name)

    def snapshot(self) -> str:
        """Hash of every file name and content: proves a read-only component changed nothing."""
        h = hashlib.sha256()
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(self.root)).encode())
                h.update(hashlib.sha256(p.read_bytes()).digest())
        return h.hexdigest()


def split_link(link: str) -> tuple:
    """bus://<folder>/<name> -> (folder, name); raises ValueError for anything else."""
    if not isinstance(link, str) or not link.startswith("bus://"):
        raise ValueError("not a bus link")
    folder, _, name = link[len("bus://"):].rpartition("/")
    if folder not in FOLDERS or not name or name in (".", ".."):
        raise ValueError("link outside the bus folders")
    return folder, name


class AgentView:
    """The only handle an agent gets: route-scoped capabilities over the shared store.

    Read: its own inbox, its own sources, shared continuation documents, responses, acks.
    Write: responses and acks (create-only). No move, edit or delete; no other agent's inbox or sources.
    """

    def __init__(self, transport: FolderTransport, agent: str):
        self._t = transport
        self.agent = agent
        self.readable = {f"inbox/{agent}", f"sources/{agent}", "continuation", "responses", "acks"}
        self.writable = {"responses", "acks"}

    def _r(self, folder):
        if folder not in self.readable:
            raise PermissionError(f"{self.agent} may not read {folder}")

    def list(self, folder):
        self._r(folder)
        return self._t.list(folder)

    def size(self, folder, name):
        self._r(folder)
        return self._t.size(folder, name)

    def read(self, folder, name):
        self._r(folder)
        return self._t.read(folder, name)

    def exists(self, folder, name):
        self._r(folder)
        return self._t.exists(folder, name)

    def read_link(self, link):
        folder, name = split_link(link)
        return self.read(folder, name)

    def put(self, folder, name, data):
        if folder not in self.writable:
            raise PermissionError(f"{self.agent} may not write {folder}")
        return self._t.put(folder, name, data)
