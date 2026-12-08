"""Opens the chatbot as its own desktop window: the Flask server runs in a background
thread, and pywebview hosts it in a plain window with no browser chrome."""
import threading

import webview

from server import app

PORT = 5151


def launch():
    thread = threading.Thread(
        target=lambda: app.run(port=PORT, debug=False, use_reloader=False),
        daemon=True,
    )
    thread.start()
    webview.create_window(
        "Tutor",
        f"http://127.0.0.1:{PORT}",
        width=420,
        height=840,
        min_size=(360, 560),
    )
    webview.start()


if __name__ == "__main__":
    launch()
