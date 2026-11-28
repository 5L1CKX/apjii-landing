import os
import sys

from .main import create_app


def run() -> None:
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    app = create_app()
    if sys.platform == "win32":
        from waitress import serve

        serve(app, host=host, port=port)
    else:
        from gunicorn.app.base import BaseApplication

        class Server(BaseApplication):
            def load_config(self):
                self.cfg.set("bind", f"{host}:{port}")
                self.cfg.set("workers", 2)

            def load(self):
                return app

        Server().run()


if __name__ == "__main__":
    run()
