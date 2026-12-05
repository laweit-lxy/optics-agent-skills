"""Check connectivity from the Python interpreter that will run an engine."""

import socket
import urllib.error
import urllib.request


def tcp() -> None:
    with socket.create_connection(("1.1.1.1", 443), timeout=5):
        pass


def https() -> None:
    try:
        with urllib.request.urlopen("https://example.com", timeout=5):
            pass
    except urllib.error.HTTPError as exc:
        # Even an HTTP error is evidence that the request reached a server.
        exc.close()


def dns() -> None:
    socket.getaddrinfo("pypi.org", 443)


def check(label, probe) -> bool:
    try:
        probe()
    except OSError as exc:
        print(f"{label}=FAIL ({type(exc).__name__}: {exc})")
        return False
    print(f"{label}=OK")
    return True


if __name__ == "__main__":
    tcp_ok = check("TCP", tcp)
    https_ok = check("HTTPS", https)
    # Windows may resolve DNS using a service outside the blocked process.
    check("DNS", dns)
    print("NET=UP" if tcp_ok or https_ok else "NET=DOWN")
