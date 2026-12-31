"""Have MuseScore convert files, without starting it anew for each one.

    convert(command, style, "in.mscx", ["out.pdf", "out.mpos"])     -> True if every file is there

A part is laid out, read back and corrected some twenty to sixty times, and starting MuseScore takes
several times as long as laying the page out. MuseScore has no way to be asked again, but it works
through a list of files (-j) one after the other. So it gets a list of files that are not there yet,
with a named pipe before and after each: it stops at a pipe until somebody opens the other end.

    go_0   file_0   done_0   go_1   file_1   done_1  ...

It waits at go_0; file_0 is written and go_0 opened; it converts file_0 and stops at done_0, which
says that the files are complete; and so on to the end of the list, after which another MuseScore is
started. The pipes themselves are no scores: MuseScore passes over them.

This needs named pipes (Linux, macOS). Without them, or where it does not work (a sandbox may not
allow it), every file is converted by a MuseScore of its own, as before; nothing else changes, and the
pages are the same. SCORE_TO_STAND_ONE_BY_ONE=1 asks for that.

Run as a program (--watch) this file starts the command after it and ends it, with everything it has
started, when its own input is closed: no MuseScore is left waiting when the script is cut off.
"""
import atexit
import errno
import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections import OrderedDict

LIST = 40           # files on one list
ALIVE = 3           # MuseScores that wait at the same time (one for the pages, one or two for looking at them as SVG)
READY = 90          # seconds to wait for a MuseScore to come to its first pipe
SOON = 20           # seconds for it to come to the next one
LONGEST = 300       # seconds for one file
# What MuseScore writes beside an .mscx, and reads with it if the container names it
BESIDE = (os.path.join("META-INF", "container.xml"), "score_style.mss", "viewsettings.json", "audiosettings.json", "automation.json")
_waiting = OrderedDict()


def _off_mark(command):
    return os.path.join(tempfile.gettempdir(), "score-to-stand-one-by-one-" + hashlib.sha1(command.encode()).hexdigest()[:12])


def _may_wait(command):
    return hasattr(os, "mkfifo") and not os.environ.get("SCORE_TO_STAND_ONE_BY_ONE") and not os.path.exists(_off_mark(command))


def _carry(from_dir, to_dir, name, how):
    if os.path.exists(os.path.join(from_dir, name)):
        os.makedirs(os.path.dirname(os.path.join(to_dir, name)), exist_ok=True)
        how(os.path.join(from_dir, name), os.path.join(to_dir, name))


class Waiting:
    """One MuseScore with its list."""

    def __init__(self, command, style, src_name, out_names):
        self.dir = tempfile.mkdtemp(prefix="parts-mscore-")
        self.src_name, self.out_names, self.next = src_name, out_names, 0
        jobs = []
        for i in range(LIST):
            slot = os.path.join(self.dir, "s%d" % i)
            os.mkdir(slot)
            for gate in ("go", "done"):
                os.mkfifo(self._gate(gate, i))
            jobs += [{"in": self._gate("go", i), "out": [os.path.join(self.dir, "none.mpos")]},
                     {"in": os.path.join(slot, src_name), "out": [os.path.join(slot, o) for o in out_names]},
                     {"in": self._gate("done", i), "out": [os.path.join(self.dir, "none.mpos")]}]
        job = os.path.join(self.dir, "job.json")
        with open(job, "w", encoding="utf-8") as f:
            json.dump(jobs, f)
        self.process = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--watch"] + shlex.split(command)
                                        + ["-f"] + (["-S", style] if style else []) + ["-j", job],
                                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def _gate(self, name, i):
        return os.path.join(self.dir, "%s_%d.mscx" % (name, i))

    def _pass(self, name, i):
        """Open the other end of a pipe if MuseScore stands at it. True, False (it is not there), or None (no such pipe)."""
        try:
            os.close(os.open(self._gate(name, i), os.O_WRONLY | os.O_NONBLOCK))
            return True
        except OSError as e:
            return False if e.errno == errno.ENXIO else None

    def _open_gate(self, name, i, seconds, before=None):
        """Wait until MuseScore stands at this pipe, and let it go on. False if it never came. MuseScore may open
        a pipe a second time after it was let go: the one before is opened again as long as it takes."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            there = self._pass(name, i)
            if there or there is None:
                return bool(there)
            if before:
                self._pass(*before)
            if self.process.poll() is not None:
                return False
            time.sleep(0.004)
        return False

    def convert(self, src, outs):
        i, self.next = self.next, self.next + 1
        slot = os.path.join(self.dir, "s%d" % i)
        shutil.copyfile(src, os.path.join(slot, self.src_name))
        if src.endswith(".mscx"):           # (without the style beside it, every distance in the file is taken for another staff size)
            for f in BESIDE:
                _carry(os.path.dirname(src), slot, f, shutil.copyfile)
        if not (self._open_gate("go", i, READY if i == 0 else SOON, before=("done", i - 1) if i else None)
                and self._open_gate("done", i, LONGEST, before=("go", i))):
            return False
        for o in outs:
            folder, name = os.path.split(o)
            stem, ext = os.path.splitext(name)
            # (an SVG or PNG has one file for each page: page-1.svg, page-2.svg)
            made = [f for f in os.listdir(slot) if f == name or f.startswith(stem + "-") and f.endswith(ext) and f[len(stem) + 1:-len(ext)].isdigit()]
            if not made:
                return False
            for f in made + (list(BESIDE) if ext == ".mscx" else []):
                _carry(slot, folder, f, shutil.move)
        shutil.rmtree(slot, ignore_errors=True)
        return True

    def end(self):
        """Let the watcher end MuseScore. Nobody waits for it: it only stands at a pipe."""
        try:
            self.process.stdin.close()
        except OSError:
            pass
        shutil.rmtree(self.dir, ignore_errors=True)


def end_all():
    while _waiting:
        _waiting.popitem()[1].end()


atexit.register(end_all)


def convert(command, style, src, outs, force=True):
    """True if every file of `outs` was made from `src`. With force=False MuseScore refuses a file it finds
    damaged, and is started for this file alone."""
    outs = [os.path.abspath(o) for o in outs]
    if force and _may_wait(command):
        key = (command, style, os.path.basename(src), tuple(os.path.basename(o) for o in outs))
        w = _waiting.pop(key, None)
        try:
            if w is None or w.next >= LIST or w.process.poll() is not None:
                if w is not None:
                    w.end()
                while len(_waiting) >= ALIVE:
                    _waiting.popitem(last=False)[1].end()
                w = Waiting(command, style, key[2], key[3])
            first = w.next == 0
            if w.convert(src, outs):
                _waiting[key] = w
                return True
        except OSError:
            first = True
        if w is not None:
            w.end()
        if first:                                   # it does not work here: no more tries, from any script
            open(_off_mark(command), "w").close()
    return alone(command, style, src, outs, force)[0]


def alone(command, style, src, outs, force=True):
    """The same with a MuseScore of its own. (all made, what it said)"""
    job = os.path.join(os.path.dirname(os.path.abspath(outs[0])), "job.json")
    with open(job, "w", encoding="utf-8") as f:
        json.dump([{"in": os.path.abspath(src), "out": outs}], f)
    try:
        # -f: accept files MuseScore's validation complains about (the Finale export needs it)
        r = subprocess.run(shlex.split(command) + (["-f"] if force else []) + (["-S", style] if style else []) + ["-j", job],
                           capture_output=True, text=True, timeout=LONGEST)
    finally:
        os.remove(job)

    def there(o):
        stem, ext = os.path.splitext(o)
        return os.path.exists(o) or os.path.exists(stem + "-1" + ext)
    missing = [o for o in outs if not there(o)]
    return not (r.returncode or missing), "exit %d, missing %s\n%s" % (r.returncode, missing, r.stderr[-1500:])


def _watch(command):
    signal.signal(signal.SIGTERM, lambda *_: None)      # (its own; what it starts has the usual one)
    p = subprocess.Popen(command, stdin=subprocess.DEVNULL)

    def until_closed():
        sys.stdin.buffer.read()
        os.killpg(os.getpgrp(), signal.SIGTERM)         # MuseScore, and the display it was started with
        time.sleep(1)
        os.killpg(os.getpgrp(), signal.SIGKILL)
    threading.Thread(target=until_closed, daemon=True).start()
    p.wait()
    time.sleep(1.5)                                     # (the rest of what it started gets its time to end)
    os._exit(p.returncode & 0xFF if p.returncode >= 0 else 1)


if __name__ == "__main__" and sys.argv[1:2] == ["--watch"]:
    _watch(sys.argv[2:])
