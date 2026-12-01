"""Which network the phones may come from: this PC's address on it right now (the phone listener binds there and the
QR code points there), and whether a request's source address belongs to it."""
import ipaddress
import time

from .auth import _addr


class Lan:
    """Phones only on the same home network as this PC: its own subnet, never another network, a VPN or the internet.
    The traffic is plain HTTP on the Wi-Fi, so use it on a home network you trust."""
    mode, port = "lan", 4971
    max_age = 7 * 86400  # a LAN pairing runs out after a week: its cookie crosses the Wi-Fi unencrypted
    RECHECK_S = 60

    def __init__(self, win, *, clock=time.monotonic, allow_public: bool = False):
        self.win, self.clock = win, clock
        self.allow_public = allow_public  # --allow-public: for a home Wi-Fi that Windows calls Public
        self.net: ipaddress.IPv4Network | None = None  # nothing is allowed until the first address() call
        self._category: tuple[str, str | None, float] | None = None  # (ip, Windows' profile, when it was read)

    def category(self, ip: str) -> str | None:
        """Windows' network profile for ip, read again after a minute (someone may switch Public to Private)."""
        c = self._category
        if c is None or c[0] != ip or self.clock() - c[2] > self.RECHECK_S:
            self._category = c = (ip, self.win.network_category(ip), self.clock())
        return c[1]

    def address(self) -> tuple[str | None, str | None]:
        ip = self.win.lan_ip()
        public = bool(ip) and self.category(ip) == "Public"
        if public and not self.allow_public:  # a café or hotel network: never listen there
            self.net = None
            return None, "Public network"
        # shortcut: a home router's usual /24; read the real prefix length if the router hands out a bigger subnet
        self.net = ipaddress.ip_network(f"{ip}/24", strict=False) if ip else None
        if not ip:
            return None, None
        return ip, ("Connected (Public network allowed)" if public else "Connected")

    def allows(self, ip: str) -> bool:
        a, net = _addr(ip), self.net
        return net is not None and a is not None and a.version == 4 and a in net
