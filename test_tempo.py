import gi
gi.require_version('Gtk','4.0')
gi.require_version('Gdk','4.0')
from gi.repository import Gdk,GLib
import tempo as t, tempfile, subprocess
from pathlib import Path

class Dummy:
    def set_paintable(self,texture): assert texture.get_width()==1024
    def set_text(self,text): self.text=text
    def get_width(self): return 800
    def get_height(self): return 800

def test_board():
    t.Gdk,t.GLib=Gdk,GLib
    original=t.save,t.reply
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'tempo.py'
        p.write_bytes(Path(t.__file__).read_bytes())
        (p.parent/'engines').symlink_to(t.root/'engines',target_is_directory=True)
        t.save=p.parent/'.tempo.json'
        t.reply=p.parent/'.reply.json'
        w=object.__new__(t.Window)
        w.engine=t.Engine()
        try:
            w.g=t.Game(w.engine)
            w.pic=w.note=w.status=w.moves=Dummy()
            w.refresh()
            w.begin(None,450,650)
            w.end(None,0,-200)
            assert w.g.moves==['e2e4']
            subprocess.run(['python3',str(p),'reply','e7e5','I matched your central pawn.'],check=True)
            w.poll()
            assert w.g.moves==['e2e4','e7e5']
            w.undo()
            w.g.mode=1
            for y in (650,450):
                w.begin(None,350,y)
                w.end(None,0,0)
            w.poll()
            assert len(w.g.moves)==2 and w.g.moves[0]=='d2d4'
            for line,last in [('f2f3 e7e5 g2g4 d8h4','Qh4#'),('e2e4 e7e5 g1f3 b8c6 f1e2 g8f6 e1g1','O-O'),('e2e4 a7a5 e4e5 d7d5 e5d6','exd6'),('a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2 b7a8n','bxa8=N')]:
                g=t.Game(w.engine)
                for m in line.split(): g.play(m)
                assert g.labels[-1]==last
        finally:
            w.engine.close()
            t.save,t.reply=original

if __name__=='__main__':
    test_board()
    print('Board tests passed')
