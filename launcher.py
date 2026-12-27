"""Tempo desktop window and the local resources owned by it."""
import errno
import signal
import sys
import threading
from http.server import HTTPServer

from web import Handler, HOST, Session
from tempo import Engine, root

APP_ID = 'local.tempo.Practice'
URL = 'http://' + HOST + '/'


class DesktopServer(HTTPServer):
    def get_request(self):
        client, address = super().get_request()
        # An idle browser connection must not hold shutdown open.
        client.settimeout(2)
        return client, address


class LocalBoard:
    def __init__(self):
        self.server = self.engine = self.thread = None

    def start(self):
        if self.server is not None:
            return
        host, port = HOST.split(':')
        # Bind first. Never adopt or stop another process on the same port.
        self.server = DesktopServer((host, int(port)), Handler)
        try:
            self.engine = Engine()
            self.server.session = Session(self.engine)
            self.thread = threading.Thread(target=self.server.serve_forever,
                                           args=(0.1,), name='tempo-http')
            self.thread.start()
        except BaseException:
            self.stop()
            raise

    def stop(self):
        if self.thread and self.thread.is_alive():
            self.server.shutdown()
            self.thread.join()
        self.thread = None
        if self.server:
            self.server.server_close()
            self.server = None
        if self.engine:
            try:
                self.engine.close()
            except OSError:
                self.engine.proc.wait()
            self.engine = None


def main():
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('WebKit2', '4.1')
    from gi.repository import Gtk, WebKit2, GLib, Gio

    app = Gtk.Application(application_id=APP_ID)
    board = LocalBoard()

    def activate(application):
        current = application.get_active_window()
        if current:
            current.present()
            return
        try:
            board.start()
        except Exception as err:
            message = str(err)
            if isinstance(err, OSError) and err.errno == errno.EADDRINUSE:
                message = ('Port 8765 is in use. If you started web.py in a terminal, '
                           'stop it with Ctrl+C and open Tempo again.')
            dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,
                                       buttons=Gtk.ButtonsType.CLOSE, text='Tempo could not start')
            dialog.format_secondary_text(message)
            dialog.run()
            dialog.destroy()
            application.quit()
            return

        window = Gtk.ApplicationWindow(application=application, title='Tempo Chess')
        window.set_default_size(1180, 760)
        window.set_icon_from_file(str(root/'tempo.svg'))
        view = WebKit2.WebView()
        view.connect('close', lambda *_: window.close())
        window.add(view)
        window.connect('destroy', lambda *_: application.quit())
        window.maximize()
        window.show_all()
        view.load_uri(URL)

    def quit_app(*_):
        app.quit()
        return GLib.SOURCE_REMOVE

    action = Gio.SimpleAction.new('stop', None)
    action.connect('activate', quit_app)
    app.add_action(action)
    app.connect('activate', activate)
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, quit_app)
    try:
        return app.run([sys.argv[0]])
    finally:
        board.stop()


if __name__ == '__main__':
    sys.exit(main())
