"""
GrobeCam — Performance Monitor
Monitors CPU and RAM usage and provides quality recommendations.
"""

import psutil
import time
import threading


class PerformanceMonitor:
    """Monitors system CPU and RAM usage for adaptive quality control."""

    def __init__(self):
        self._lock = threading.Lock()
        self._cpu_percent = 0.0
        self._ram_mb = 0.0
        self._running = False
        self._thread = None
        self._history_cpu = []
        self._history_size = 5
        self._start_background_polling()

    def _start_background_polling(self):
        """Start background thread to poll system stats."""
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def _poll_loop(self):
        """Background loop that refreshes stats every second."""
        while self._running:
            try:
                cpu = psutil.cpu_percent(interval=0.5)
                ram = psutil.Process().memory_info().rss / (1024 * 1024)
                with self._lock:
                    self._cpu_percent = cpu
                    self._ram_mb = ram
                    self._history_cpu.append(cpu)
                    if len(self._history_cpu) > self._history_size:
                        self._history_cpu.pop(0)
            except Exception:
                pass
            time.sleep(0.5)

    def get_cpu_percent(self) -> float:
        """Return the latest CPU usage percentage (0–100)."""
        with self._lock:
            return self._cpu_percent

    def get_ram_mb(self) -> float:
        """Return RAM usage of current process in megabytes."""
        with self._lock:
            return self._ram_mb

    def get_avg_cpu(self) -> float:
        """Return rolling average CPU over last N samples."""
        with self._lock:
            if not self._history_cpu:
                return 0.0
            return sum(self._history_cpu) / len(self._history_cpu)

    def get_recommendation(self) -> str:
        """
        Returns a human-readable recommendation string based on current load.
        Used to show smart suggestions in the UI.
        """
        cpu = self.get_avg_cpu()
        ram = self.get_ram_mb()

        if cpu > 85:
            return "⚠ High CPU! Switch to Performance mode to reduce load."
        elif cpu > 70:
            return "CPU is elevated — consider switching to Balanced or Performance mode."
        elif ram > 800:
            return "High RAM usage detected. Close other applications."
        elif cpu < 30:
            return "System load is low. You can try Quality mode for better edges."
        else:
            return "System running optimally."

    def should_reduce_quality(self) -> bool:
        """Returns True if the system is under heavy load and quality should be reduced."""
        return self.get_avg_cpu() > 80

    def should_increase_quality(self) -> bool:
        """Returns True if the system has headroom to increase quality."""
        return self.get_avg_cpu() < 50

    def stop(self):
        """Stop the background polling thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
