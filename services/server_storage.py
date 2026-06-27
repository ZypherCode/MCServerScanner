from models import ServerInfo, ServerInfoList, Filters


class ServerStorage:
    def __init__(self):
        self._servers = dict()

    def __len__(self):
        return len(self._servers)

    def add(self, server: ServerInfo, pull: bool = True):
        """
        If a server already exist and `pull` is **True** only `server.status`
        will be replaced. \n
        Else a server will fully replaced.
        """
        if server.address in self._servers and pull:
            self._servers[server.address].status = server.status
        else:
            self._servers[server.address] = server

    def add_servers(self, servers: list[ServerInfo] | ServerInfoList, pull: bool = True):
        """Uses `ServerStorage.add()` for each server in `servers`"""
        for server in servers:
            self.add(server, pull)

    def clear(self):
        self._servers.clear()

    def remove(self, address: str, default: ServerInfo | None = None) -> ServerInfo:
        """
        Remove a server by address.

        Returns the removed server. If the address is absent,
        returns `default`.
        """
        return self._servers.pop(address, default)

    def get(self, address: str, default: ServerInfo | None = None) -> ServerInfo:
        return self._servers.get(address, default)

    def all(self) -> ServerInfoList:
        return ServerInfoList(self._servers.values())

    def is_not_empty(self) -> bool:
        return self._servers

    def favorites(self) -> ServerInfoList:
        favorites = ServerInfoList()
        for server in self._servers:
            if server.favorite:
                favorites.append(server)

        return favorites

    def filtered(self, filters: Filters) -> ServerInfoList:
        """Returns a list of servers wich **filtered** by `filters` and **sorted**."""

        filtered = ServerInfoList()
        for server in self.all():
            if filters.version is not None:
                if server.status.version.name != filters.version:
                    continue

            if filters.modded is not None:
                if not filters.modded and server.status.forge_data:
                    continue
                elif filters.modded and not server.status.forge_data:
                    continue

            if filters.public is not None:
                if not filters.public and server.is_public():
                    continue
                if filters.public and server.is_lan():
                    continue

            if filters.aviable_only and server.status.latency < 0:
                continue
            if filters.has_players_only and not server.status.players.online:
                continue
            if filters.has_icon_only and not server.status.icon:
                continue
            if filters.favorites_only and not server.favorite:
                continue
            if filters.max_ping and server.status.latency > filters.max_ping:
                continue

            if filters.search_line:
                if filters.search_line not in server.status.motd.to_plain().lower():
                    continue

            filtered.append(server)

        match filters.sort_type:
            case "Ping":
                def key(x): return x.status.latency
            case "Online":
                def key(x): return x.status.players.online
            case "MOTD":
                def key(x): return x.status.motd.to_plain()
            case "Version":
                def key(x): return x.status.version.protocol

        # I use XOR (^) here because I would like to see servers with
        # more online on the top when `inverse` is unchecked and vice versa
        filtered.sort(key=key, reverse=filters.reverse_sort
                      ^ (filters.sort_type == "Online"))

        return filtered
