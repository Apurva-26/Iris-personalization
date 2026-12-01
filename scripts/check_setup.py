import sqlite3

import sqlite_vec
import torch


def check_mps():
    """
    note to self:
    no args, no return
    raises SystemExit if the M4's GPU isn't usable through torch
    """
    available = torch.backends.mps.is_available()
    print(f"MPS available: {available}")
    if not available:
        raise SystemExit("MPS is not available on this machine")


def check_sqlite_vec():
    """
    note to self:
    no args, no return
    prints the loaded sqlite-vec extension's version, to confirm it loads at all
    """
    conn = sqlite3.connect(":memory:")
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    (version,) = conn.execute("select vec_version()").fetchone()
    print(f"sqlite-vec version: {version}")


if __name__ == "__main__":
    check_mps()
    check_sqlite_vec()
    print("Setup OK.")
