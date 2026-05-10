"""Mode A: tail a log file, emitting new lines as they arrive. Handles rotation."""
import asyncio
import os
import sys
from typing import Callable, Awaitable


async def tail_file(filepath: str, on_line: Callable[[str], Awaitable[None]]) -> None:
    """Tail a log file and call on_line for each new line. Handles log rotation."""
    inode = None

    with open(filepath, "r") as f:
        f.seek(0, 2)  # start at end — don't replay history
        inode = os.fstat(f.fileno()).st_ino

        while True:
            line = f.readline()
            if line:
                await on_line(line.rstrip("\n"))
            else:
                await asyncio.sleep(0.1)
                # Detect rotation: file replaced or truncated
                try:
                    current_inode = os.stat(filepath).st_ino
                    current_size = os.stat(filepath).st_size
                    pos = f.tell()
                    if current_inode != inode or current_size < pos:
                        # Reopen
                        inode = current_inode
                        f.close()
                        f = open(filepath, "r")
                        f.seek(0, 2)
                except FileNotFoundError:
                    await asyncio.sleep(1)


async def tail_stdin(on_line: Callable[[str], Awaitable[None]]) -> None:
    """Read log lines from stdin asynchronously."""
    loop = asyncio.get_event_loop()
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await loop.connect_read_pipe(lambda: protocol, sys.stdin)

    while True:
        try:
            line = await reader.readline()
            if not line:
                break
            await on_line(line.decode(errors="replace").rstrip("\n"))
        except Exception:
            break
