import http.client
import socket
import launcher


def test_shutdown():
    board = launcher.LocalBoard()
    other = launcher.LocalBoard()
    try:
        board.start()
        proc = board.engine.proc
        board.start()
        assert board.engine.proc is proc
        try:
            other.start()
        except OSError:
            pass
        else:
            raise AssertionError('Second instance started')
        con = http.client.HTTPConnection(launcher.HOST, timeout=4)
        con.request('GET', '/state')
        assert con.getresponse().status == 200
        con.close()
    finally:
        other.stop()
        board.stop()
        board.stop()
    assert proc.poll() == 0
    with socket.socket() as sock:
        assert sock.connect_ex(('127.0.0.1',8765)) != 0
    board.start()
    board.stop()


if __name__ == '__main__':
    test_shutdown()
    print('Launcher startup, duplicate protection, shutdown and restart passed.')
