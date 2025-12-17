from gi.repository import (
    Nautilus,  # pyright: ignore[reportAttributeAccessIssue]
    GObject,
    GLib,
)

import os
import subprocess
from pathlib import Path
import shutil

from ext_lib import popups

SFTP_DIR = Path("/mnt/sftp").resolve()

ENV = os.environ.copy()
ENV["SSH_AUTH_SOCK"] = subprocess.check_output(
    ["bash", "-lc", 'printf %s "$SSH_AUTH_SOCK"'],
    text=True,
).strip()


class SFTP(GObject.GObject, Nautilus.MenuProvider):
    # Right-click empty background
    def get_background_items(self, current_folder, file=None):
        path = current_folder.get_location().get_path()

        if not path:
            return []

        path = Path(path).resolve()

        if path != SFTP_DIR:
            return []

        item = Nautilus.MenuItem(
            name="SFTP::NewSFTPConnection",
            label="New SFTP Connection",
            tip="Create a new SFTP connection",
        )

        def _activate(_menu_item):
            GLib.idle_add(self.new_sftp_connection)

        item.connect("activate", _activate)
        return [item]

    def new_sftp_connection(self):
        def _callback(text: str | None):
            if not text:
                return

            # Normalize and split at a possible path specifier
            text = text.strip()
            parts = text.split(":")

            # No colon was supplied, add root path.
            if len(parts) == 1:
                parts.append("/")

            # Save just the host and rejoin the path
            host = parts[0]
            text = ":".join(parts)

            mount_path = SFTP_DIR / host

            # This host is already mounted
            if mount_path.exists() and mount_path.is_mount():
                popups.notification("Success", "SFTP connection already active")
                return

            # Create the mount dir
            mount_path.mkdir(exist_ok=True)

            # Attempt to mount the host
            try:
                subprocess.run(
                    ["sshfs", text, str(mount_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                    env=ENV,
                )
            except subprocess.CalledProcessError as err:
                # Cleanup and display the error
                shutil.rmtree(mount_path)
                popups.error("Mount Failed", err.stderr.strip())
                return

            popups.notification("Success", "Activated SFTP connection")

        popups.input(_callback, "New SFTP Connection")

    # Right-click on a folder (selection context menu)
    def get_file_items(self, files):
        if not files:
            return []

        resolved_files = []

        for file in files:
            if not file.is_directory():
                return []

            path = file.get_location().get_path()
            if not path:
                return []

            path = Path(path).resolve()

            # Check if this path is a direct child of the SFTP directory
            if not len(path.relative_to(SFTP_DIR).parts) == 1:
                return []

            if not path.is_mount():
                return []

            resolved_files.append(path)

        label = (
            "Remove SFTP Connection"
            if len(resolved_files) == 1
            else "Remove SFTP Connections"
        )

        item = Nautilus.MenuItem(
            name="SFTP::RemoveSFTPConnection",
            label=label,
            tip="Unmount and remove an active SFTP connection",
        )

        def _activate(_menu_item):
            GLib.idle_add(self.remove_sftp_connections, resolved_files)

        item.connect("activate", _activate)
        return [item]

    def remove_sftp_connections(self, mount_paths: list[Path]):
        errs = []

        for mount_path in mount_paths:
            try:
                subprocess.run(
                    ["umount", mount_path], check=True, capture_output=True, text=True
                )
                try:
                    mount_path.rmdir()
                except:
                    errs.append(f"{mount_path.name}: Failed to remove folder")
            except subprocess.CalledProcessError as err:
                errs.append(f"{mount_path.name}: {err.stderr}")

        plural = "Connection" if len(mount_paths) == 1 else "Connections"

        if len(errs) > 0:
            popups.error(f"Failed to Unmount {plural}", "\n".join(errs))
        else:
            popups.notification("Success", f"Removed SFTP {plural}")
