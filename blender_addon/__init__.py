"""Jarvis Blender remote-control addon.

Install via Edit > Preferences > Add-ons > Install..., pick this directory
zipped up (or point Blender's addon path at it directly for development),
then enable "Jarvis Voice Control". While enabled, it runs a local HTTP
server (see server.py) inside Blender's own process that the Jarvis backend
(modules/blender_control/ws_client.py) talks to — no separate process, no
extra dependencies beyond Blender's own bundled Python.
"""

bl_info = {
    "name": "NABVE Voice Control",
    "author": "NABVE",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "N/A — background service, no UI panel",
    "description": "Lets the NABVE voice assistant control Blender (objects, modifiers, materials, render, ...) over a local HTTP connection.",
    "category": "System",
}

from . import server


def register() -> None:
    server.start()


def unregister() -> None:
    server.stop()


if __name__ == "__main__":
    register()
