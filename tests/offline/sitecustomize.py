"""CI-only template: copy to the engine venvs, never to a user install."""

import os
import sys


AUDIT_LOG = os.environ.get("OFFLINE_AUDIT_LOG")
NETWORK_EVENTS = {
    "socket.connect",
    "socket.sendto",
    "socket.sendmsg",
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.getnameinfo",
    "urllib.Request",
    "http.client.connect",
}


def deny_network(event, _args):
    if event not in NETWORK_EVENTS:
        return
    try:
        with open(AUDIT_LOG, "a", encoding="utf-8") as log:
            log.write(event + "\n")
        print(f"Offline audit blocked {event}", file=sys.stderr, flush=True)
    finally:
        # A catchable exception (including SystemExit) could hide an attempt.
        os._exit(86)


if AUDIT_LOG:
    sys.addaudithook(deny_network)
