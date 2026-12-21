"""Region styles (D18 P3b). load("hanoi") -> module styles/hanoi.py. A region json names its style in `style`."""
import importlib


def load(name):
    try:
        return importlib.import_module("styles." + name)
    except ModuleNotFoundError as e:
        if e.name != "styles." + name:
            raise
        raise SystemExit("unknown style %r: no pipeline/styles/%s.py" % (name, name))
