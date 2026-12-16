import shutil
import subprocess


def announce(title, body, run=None):
    notify = shutil.which("up-notify")
    argv = [notify, "send", title, body] if notify else None
    if argv is None and shutil.which("notify-send"):
        argv = ["notify-send", title, body]
    if argv is None:
        print(f"{title}: {body}")
        return
    if run is None:
        subprocess.run(argv, check=False)
    else:
        run(argv)
