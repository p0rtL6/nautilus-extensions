import gi

gi.require_version("Notify", "0.7")

from gi.repository import GLib, Notify
from typing import Callable
import subprocess

_notify_inited = False


def input(callback: Callable[[str | None], None], title: str, message: str = ""):
    p = subprocess.Popen(
        ["zenity", "--entry", f"--title={title}", f"--text={message}"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        start_new_session=True,
    )

    def _child_done(pid, status):
        try:
            out = p.stdout.read() if p.stdout else ""
        except Exception:
            out = ""
        finally:
            if p.stdout:
                p.stdout.close()

        rc = p.wait()
        text = out.rstrip("\n") if rc == 0 else None
        callback(text)

    GLib.child_watch_add(p.pid, _child_done)


def info(title: str, message: str = ""):
    subprocess.Popen(
        ["zenity", "--info", f"--title={title}", f"--text={message}"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


def error(title: str, message: str = ""):
    subprocess.Popen(
        ["zenity", "--error", f"--title={title}", f"--text={message}"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


def notification(summary: str, body: str = "", icon: str | None = None) -> None:
    global _notify_inited
    if not _notify_inited:
        Notify.init()
        _notify_inited = True

    n = Notify.Notification.new(summary, body, icon)
    n.show()
