"""What the shared scripts need to know about this game."""
TITLE = "WRC 4"
NAME = "WRC4"  # packages, folders and the memory card
PROJECT = "wrc-4"
DATA = "WRC4_DATA"
EDITIONS = {"SCES-52389": "--pal"}  # serial of each known edition -> video option for the runner
PROGRAM = "a160d05d8142d7a4b7955a664f6ce40f0671a2f915f22f8335da77cfdf8b1dbe"  # SHA-256 of its boot program
VERSION = "1.00"  # and the version its SYSTEM.CNF names
# From power-on with a blank card into a quick race: tests/NAME.route and the frame it ends at.
ROUTES = {"prepare": 15000}
