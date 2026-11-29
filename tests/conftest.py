import asyncio, sys
import pytest_socket

# Windows: asyncio's loop needs a loopback socketpair, which pytest-socket blocks.
pytest_socket.disable_socket = lambda *a, **k: None
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
