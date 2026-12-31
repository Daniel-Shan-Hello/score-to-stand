"""Open a PDF for reading its characters and lines: pdfplumber, made quick.

    with pdf_pages.open(path) as doc:       # in place of pdfplumber.open(path)
        doc.pages[0].chars

What comes back is a pdfplumber document with the same objects, number for number. Two things make
it quicker, because a part is rendered and read back many times:

  - A file is read once. Several functions look at the same rendering one after the other; they get
    the same document as long as the bytes of the file are the same (the last few are kept). So
    nobody may change the objects of a page in place; copy them first.
  - The drawing instructions of a page are cut into words by one regular expression. pdfminer does it
    letter by letter in Python, which took three quarters of the time of every reading. A page with
    something in it that the expression does not know (an escaped string, a picture in the page, a
    comment) is read by pdfminer itself, as is every page if pdfminer is another than expected.

Set SCORE_TO_STAND_SLOW_PDF=1 to read everything with pdfminer (to compare).
"""
import hashlib
import io
import os
import re
from collections import OrderedDict

import pdfplumber

KEEP = 6                # documents
_kept = OrderedDict()   # {hash of the bytes: document}

try:
    from pdfminer import pdfinterp
    from pdfminer.pdftypes import stream_value
    from pdfminer.psparser import KWD, LIT, PSKeyword, keyword_name
    _original = pdfinterp.PDFPageInterpreter.execute
except (ImportError, AttributeError):
    pdfinterp = _original = None

# Order: a number, a hex string, a plain string, a name, an array's brackets, a word. "other" is
# whatever is left: then the page is given back to pdfminer. A number has to end where pdfminer ends it.
TOKEN = re.compile(rb"""
    [\x00\t\n\x0c\r\ ]*(?:
      (?P<real>[-+]?\d*\.\d*)(?=[^0-9.]|$)
    | (?P<whole>[-+]?\d+)(?=[^0-9.]|$)
    | <(?P<hex>[0-9A-Fa-f\s]*)>
    | \((?P<string>[^()\\\r]*)\)
    | /(?P<name>[^\#/%\[\]()<>{}\s]*)(?=[/%\[\]()<>{}\s]|$)
    | (?P<open>\[) | (?P<close>\])
    | (?P<word>[A-Za-z][^\#/%\[\]()<>{}\s]*)(?=[\#/%\[\]()<>{}\s]|$)
    | (?P<quote>['"])
    | (?P<end>$)
    | (?P<other>.)
    )""", re.VERBOSE | re.DOTALL)
UNKNOWN = {b"BI", b"ID", b"EI"}         # a picture inside the page


def _tokens(data):
    """The operands and operators of a content stream as pdfminer gives them, or None."""
    out, stack = [], None
    add = out.append
    names, words = {}, {}
    for m in TOKEN.finditer(data):
        kind = m.lastgroup
        if kind == "real":
            t = m.group("real")
            try:
                v = float(t)
            except ValueError:
                return None
        elif kind == "whole":
            v = int(m.group("whole"))
        elif kind == "word":
            t = m.group("word")
            v = words.get(t)
            if v is None:
                if t in UNKNOWN:
                    return None
                v = True if t == b"true" else False if t == b"false" else KWD(t)
                words[t] = v
            if v is True or v is False:
                pass
        elif kind == "hex":
            t = b"".join(m.group("hex").split())
            if len(t) % 2:
                return None
            v = bytes.fromhex(t.decode("ascii"))
        elif kind == "name":
            t = m.group("name")
            v = names.get(t)
            if v is None:
                try:
                    v = names[t] = LIT(t.decode("utf-8"))
                except UnicodeDecodeError:
                    return None
        elif kind == "string":
            v = m.group("string")
        elif kind == "open":
            if stack is not None:
                return None
            stack, out_, add = [], out, None
            add = stack.append
            continue
        elif kind == "close":
            if stack is None:
                return None
            v, stack = stack, None
            add = out.append
        elif kind == "quote":
            v = KWD(m.group("quote"))
        elif kind == "end":
            break
        else:
            return None
        if stack is not None and isinstance(v, PSKeyword):
            return None                 # (a word inside an array)
        add(v)
    return None if stack is not None else out


def _execute(self, streams):
    """PDFPageInterpreter.execute with the words cut by _tokens. The bookkeeping of the streams that
    are being read (a stream that names itself) is pdfminer's; only pages of one stream come here."""
    try:
        streams = list(streams)
        if len(streams) != 1:
            return _original(self, streams)
        stream = stream_value(streams[0])
        if stream.objid is None or stream.objid in getattr(self, "parent_stream_ids", ()):
            return _original(self, streams)
        tokens = _tokens(stream.get_data())
    except (AttributeError, TypeError, ValueError):
        tokens = None
    if tokens is None:
        return _original(self, streams)
    ids = getattr(self, "stream_ids", None)
    if ids is not None:
        ids.clear()
        ids.add(stream.objid)
    methods = {}
    for obj in tokens:
        if obj.__class__ is not PSKeyword:
            self.argstack.append(obj)           # (an operator can put another list there)
            continue
        got = methods.get(obj)
        if got is None:
            name = keyword_name(obj)
            func = getattr(self, "do_%s" % name.replace("*", "_a").replace('"', "_w").replace("'", "_q"), None)
            got = methods[obj] = (func, func.__code__.co_argcount - 1 if func else 0)
        func, nargs = got
        if func is None:
            continue
        if nargs:
            args = self.pop(nargs)
            if len(args) == nargs:
                func(*args)
        else:
            func()


if _original is not None and not os.environ.get("SCORE_TO_STAND_SLOW_PDF"):
    pdfinterp.PDFPageInterpreter.execute = _execute


class _Shared:
    """The document in a with statement that does not close it: the next reader may want it."""

    def __init__(self, doc):
        self.doc = doc

    def __enter__(self):
        return self.doc

    def __exit__(self, *_):
        return False


def open(path):                                         # noqa: A001 (as pdfplumber calls it)
    """The document at `path`, for a with statement. The same bytes give the same document."""
    with io.open(path, "rb") as f:
        data = f.read()
    key = hashlib.sha1(data).hexdigest()
    doc = _kept.get(key)
    if doc is None:
        doc = pdfplumber.open(io.BytesIO(data))
        _kept[key] = doc
        while len(_kept) > KEEP:
            _kept.popitem(last=False)[1].close()
    else:
        _kept.move_to_end(key)
    return _Shared(doc)


def open_own(path):
    """A document nobody else gets, for a reader that changes the objects of its pages."""
    return pdfplumber.open(path)
