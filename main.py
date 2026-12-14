import os
import sys
import webview
from backend import PocketRadioAPI

DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 720


def resource_path(relative_path):
    """Works both during development and inside PyInstaller --onefile bundle."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def main():
    api = PocketRadioAPI()
    ui_path = resource_path(os.path.join("ui", "index.html"))

    saved_size = api.state.get("window_size", [DEFAULT_WIDTH, DEFAULT_HEIGHT])
    try:
        init_w = max(680, min(1920, int(saved_size[0])))
        init_h = max(520, min(1080, int(saved_size[1])))
    except Exception:
        init_w, init_h = DEFAULT_WIDTH, DEFAULT_HEIGHT

    api.set_initial_normal_size(init_w, init_h)

    window = webview.create_window(
        title="PocketRadio India",
        url=ui_path,
        width=init_w,
        height=init_h,
        min_size=(400, 80),
        resizable=True,
        frameless=True,
        easy_drag=False,
        background_color="#16181D",
        js_api=api,
    )

    api.attach_window(window)

    def on_closing():
        api.shutdown()

    window.events.closing += on_closing
    webview.start(debug=False)


if __name__ == "__main__":
    main()