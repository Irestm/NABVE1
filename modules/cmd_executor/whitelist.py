from __future__ import annotations


WHITELIST: dict[str, list[str] | dict[str, list[str]]] = {
    "list_home_dir": ["ls", "-la"],
    "uptime": ["uptime"],
    "disk_usage": {
        "Linux": ["df", "-h"],
        "Darwin": ["df", "-h"],
        "Windows": ["wmic", "logicaldisk", "get", "size,freespace,caption"],
    },
}
