from dataclasses import dataclass


@dataclass
class Filters:
    """Contains an information about **filtration** and **sorting**."""

    version: str | None = None
    """Disabled if `None`"""

    modded: bool | None = None
    """Disabled if `None`"""

    public: bool | None = None
    """Disabled if `None`"""

    aviable_only: bool = False
    has_players_only: bool = False
    has_icon_only: bool = False
    favorites_only: bool = False

    max_ping: int = 0
    """Disabled if `0`"""

    search_line: str = ""
    """Fit if it's in the `motd.lower()`\n
    Disabled if empty"""

    sort_type: str = "Ping"
    """Allowed types:
        `Ping`
        `Online`
        `MOTD`
        `Version`"""

    reverse_sort: bool = False
