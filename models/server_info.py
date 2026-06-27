import base64
from dataclasses import dataclass, field
from datetime import datetime

from mcstatus.responses import JavaStatusResponse


class ServerInfoList(list):
    def addresses(self) -> list[str]:
        """Returns only addresses of servers"""
        return [server.address for server in self]


@dataclass
class ServerInfo:
    address: str
    """Server address in the format ``ip:port``"""

    status: JavaStatusResponse
    """Object received from mcstatus"""

    favorite: bool = False
    """Indicates whether the server is a favorite"""

    tags: set[str] = field(default_factory=set)
    first_seen: datetime = field(default_factory=datetime.now)
    last_seen: datetime = field(default_factory=datetime.now)

    def bytes_icon(self) -> bytes:
        """Already decoded image from Base64"""
        if not self.status.icon:
            return

        base64_string = self.status.icon
        if ',' in base64_string:
            base64_string = base64_string.split(',')[1]

        image_bytes = base64.b64decode(base64_string)
        return image_bytes

    def is_lan(self):
        return (
            self.status.players.max == 8
            and " - " in self.status.motd.to_plain()
        )

    def is_public(self):
        return (
            self.status.players.max != 8
            or " - " not in self.status.motd.to_plain()
        )
