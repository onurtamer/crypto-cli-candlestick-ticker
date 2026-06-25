"""
Price alert system with sound and desktop notification support.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Any


class AlertManager:
    """Track price thresholds and fire alerts when breached."""

    def __init__(
        self,
        above: float | None = None,
        below: float | None = None,
    ) -> None:
        self.above = above
        self.below = below
        self._above_fired = False
        self._below_fired = False

    @property
    def active(self) -> bool:
        return self.above is not None or self.below is not None

    def check(self, price: float) -> list[str]:
        """Return a list of triggered alert messages (may be empty)."""
        msgs: list[str] = []
        if self.above is not None and price >= self.above and not self._above_fired:
            msgs.append(
                f"ALERT: Price {price:,.2f} crossed ABOVE {self.above:,.2f}"
            )
            self._above_fired = True
        elif self.above is not None and price < self.above:
            self._above_fired = False  # Reset so it can fire again

        if self.below is not None and price <= self.below and not self._below_fired:
            msgs.append(
                f"ALERT: Price {price:,.2f} dropped BELOW {self.below:,.2f}"
            )
            self._below_fired = True
        elif self.below is not None and price > self.below:
            self._below_fired = False

        return msgs


def play_sound() -> None:
    """Play a short alert beep.  Works cross-platform."""
    if sys.platform == "win32":
        try:
            import winsound  # type: ignore[import-not-found]
            winsound.Beep(1000, 300)
            winsound.Beep(1500, 200)
        except Exception:
            print("\a", end="", flush=True)
    else:
        print("\a", end="", flush=True)


def send_notification(title: str, message: str) -> None:
    """Best-effort desktop toast.  Falls back silently on failure."""
    try:
        if sys.platform == "win32":
            # PowerShell toast — no extra packages needed
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager,"
                " Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
                "$xml = [Windows.UI.Notifications.ToastNotificationManager]::"
                "GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]"
                "::ToastText02); "
                "$nodes = $xml.GetElementsByTagName('text'); "
                f"$nodes.Item(0).AppendChild($xml.CreateTextNode('{title}')); "
                f"$nodes.Item(1).AppendChild($xml.CreateTextNode('{message}')); "
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
                "[Windows.UI.Notifications.ToastNotificationManager]::"
                "CreateToastNotifier('Crypto-CLI').Show($toast)"
            )
            subprocess.Popen(
                ["powershell", "-WindowStyle", "Hidden", "-Command", ps],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif sys.platform == "darwin":
            subprocess.Popen(
                ["osascript", "-e", f'display notification "{message}" with title "{title}"'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.Popen(
                ["notify-send", title, message],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass  # Desktop notifications are best-effort
