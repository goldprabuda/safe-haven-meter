"""Shared by all topic folders: T('Tamil', 'English') marks a text in both languages, pick() takes one language out of a screen."""
T = lambda ta, en: {'ta': ta, 'en': en}


def pick(o, l):
    if isinstance(o, dict): return o[l] if set(o) == {'ta', 'en'} else {k: pick(v, l) for k, v in o.items()}
    return [pick(x, l) for x in o] if isinstance(o, list) else o
