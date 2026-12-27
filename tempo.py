import subprocess, re, json, sys
from pathlib import Path
from datetime import date

root = Path(__file__).resolve().parent
save = root / '.tempo.json'
reply = root / '.reply.json'
files = 'abcdefgh'
names = dict(p='pawn', n='knight', b='bishop', r='rook', q='queen', k='king')
squares = [f+str(r) for r in range(8,0,-1) for f in files]

class Engine:
    def __init__(self):
        binary = root / 'engines/current'
        if not binary.is_file():
            binary = root / 'engines/stockfish-18/stockfish-ubuntu-x86-64-avx2'
        self.proc = subprocess.Popen([binary],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.version = self.proc.stdout.readline().split(' by')[0]
        self.ask('setoption name Threads value 1\nsetoption name Hash value 16\nisready','readyok')
    def ask(self, command, end):
        print(command, file=self.proc.stdin, flush=True)
        lines = []
        for line in self.proc.stdout:
            lines.append(line.strip())
            if line.startswith(end):
                return lines
        raise RuntimeError('Stockfish stopped')
    def close(self):
        print('quit', file=self.proc.stdin, flush=True)
        self.proc.wait()
    def position(self, moves):
        return 'position startpos moves ' + ' '.join(moves)
    def inspect(self, moves):
        lines = self.ask(self.position(moves)+'\nd\ngo perft 1','Nodes searched')
        fen = next(l[5:] for l in lines if l.startswith('Fen:'))
        check = any(l.startswith('Checkers: ') for l in lines)
        legal = [l.split(':')[0] for l in lines if re.fullmatch('[a-h][1-8][a-h][1-8][qrbn]?: 1',l)]
        board = dict(zip(squares,re.sub('[1-8]',lambda m: '.'*int(m[0]),fen.split()[0].replace('/',''))))
        return dict(fen=fen,check=check,legal=legal,board=board)
    def search(self,moves,skill=20):
        cmd=f'setoption name Skill Level value {skill}\n'+self.position(moves)+'\ngo nodes 18000'
        lines = self.ask(cmd,'bestmove')
        score = 0
        for line in lines:
            m = re.search(r'score (cp|mate) (-?\d+)',line)
            if m and 'multipv 1 ' in line:
                score=int(m[2]) if m[1]=='cp' else (10000 if int(m[2])>0 else -10000)
        return lines[-1].split()[1],score

def notation(pos,m):
    a,b=m[:2],m[2:4]
    piece=pos['board'][a].upper()
    if piece=='K' and abs(ord(a[0])-ord(b[0]))==2:
        return 'O-O' if b[0]=='g' else 'O-O-O'
    capture=pos['board'][b]!='.' or piece=='P' and a[0]!=b[0]
    prefix=piece
    if piece=='P':
        prefix=a[0] if capture else ''
    else:
        others=[x[:2] for x in pos['legal'] if x[2:4]==b and x!=m and pos['board'][x[:2]].upper()==piece]
        if others:
            prefix+=a[0] if all(x[0]!=a[0] for x in others) else a[1] if all(x[1]!=a[1] for x in others) else a
    return prefix+('x' if capture else '')+b+('='+m[4].upper() if len(m)>4 else '')

def explain(pos,m):
    p=pos['board'][m[:2]].lower()
    target=m[2:4]
    victim=pos['board'][target].lower()
    text=f'{notation(pos,m)}  ·  Move the {names[p]} from {m[:2]} to {target}. '
    if len(m)>4: return text+'Promote the pawn to a '+names[m[4]]+'.'
    if victim!='.': return text+'This captures a '+names[victim]+'. Check for a recapture.'
    if notation(pos,m).startswith('O'): return text+'Castling also brings the rook into play.'
    if p=='p' and target in ('e4','d4','e5','d5'): return text+'This claims space in the center.'
    if p in 'nb' and m[1] in '18': return text+'This develops a minor piece.'
    return text+'Look for checks and captures your opponent could play next.'

class Game:
    side = 'w'
    def __init__(self,engine,mode=0):
        self.engine=engine
        self.mode=mode
        self.started=date.today().strftime('%Y.%m.%d')
        self.resigned=None
        self.finished_as=None
        self.moves=[]
        self.history=[engine.inspect([])]
        self.labels=[]
        self.note='Start by controlling the center. Try e4 or d4 to open a path for a bishop.'
    @property
    def pos(self): return self.history[-1]
    def result(self):
        if self.resigned:
            return ('Black' if self.resigned=='w' else 'White')+' wins by resignation'
        p=self.pos
        if not p['legal']:
            if p['check']: return ('White' if len(self.moves)%2 else 'Black')+' wins by checkmate'
            return 'Draw by stalemate'
        if int(p['fen'].split()[4])>=100: return 'Draw · 50 moves'
        if sum(x['fen'].split()[:4]==p['fen'].split()[:4] for x in self.history)>=3: return 'Draw · repetition'
        material=[(i,x.lower()) for i,x in enumerate(p['board'].values()) if x.lower() not in '.k']
        if not material or len(material)==1 and material[0][1] in 'bn' or (
                all(x=='b' for i,x in material) and len({(i//8+i%8)%2 for i,x in material})==1):
            return 'Draw · insufficient material'
        return ''
    def play(self,m,review=False):
        p=self.pos
        if m not in p['legal'] or self.result(): raise ValueError('Illegal move')
        label=notation(p,m)
        if review: best,score=self.engine.search(self.moves)
        self.moves.append(m)
        self.history.append(self.engine.inspect(self.moves))
        self.labels.append(label+('+' if self.pos['legal'] else '#') if self.pos['check'] else label)
        if review:
            if m==best: self.note='Top engine choice. '+explain(p,m)
            elif not self.result():
                counter,after=self.engine.search(self.moves)
                if score+after>100:
                    self.note=f'Watch out for {notation(self.pos,counter)}. Try undoing and playing '+explain(p,best)
                else: self.note=explain(p,m)
    def undo(self,single=False):
        self.finished_as=None
        if self.resigned:
            self.resigned=None
            self.note='Resignation undone.'
            return
        count=min(len(self.moves),1) if single else min(len(self.moves)-(self.side=='b'),1 if len(self.moves)%2!=(self.side=='b') else 2)
        for _ in range(count):
            self.history.pop()
            self.moves.pop()
            self.labels.pop()
        self.note='Try a different move. What will it attack or defend?'
    def store(self):
        tmp=save.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(mode=self.mode,moves=self.moves,fen=self.pos['fen'],note=self.note)))
        tmp.replace(save)

def paint(game,selected=None,hint=None,drag=None,size=1024):
    import cairo
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,size,size)
    c=cairo.Context(surface)
    c.scale(size/800,size/800)
    def color(h): c.set_source_rgb(*(int(h[i:i+2],16)/255 for i in (0,2,4)))
    def glyph(x,y,p):
        c.select_font_face('DejaVu Sans')
        c.set_font_size(90)
        for base,ink in ([(9818,'fffaf0'),(9812,'192f2d')] if p.isupper() else [(9818,'192f2d')]):
            s=chr(base+'kqrbnp'.index(p.lower()))
            a,b,w,h,*_=c.text_extents(s)
            c.move_to(x-w/2-a,y-h/2-b)
            color(ink)
            c.show_text(s)
    for i,s in enumerate(squares):
        r,f=divmod(i,8)
        x,y=f*100,r*100
        dark=(f+r)%2
        fill=['eee9d6','749788'][dark]
        if game.moves and s in (game.moves[-1][:2],game.moves[-1][2:4]): fill=['f6e6a1','c4be67'][dark]
        if hint and s in (hint[:2],hint[2:4]): fill='8ac8da'
        if selected==s: fill='edbb68'
        p=game.pos['board'][s]
        if game.pos['check'] and p==('k' if len(game.moves)%2 else 'K'): fill='e98770'
        color(fill)
        c.rectangle(x,y,100,100); c.fill()
        color('f7f4df' if dark else '496c60')
        c.select_font_face('DejaVu Sans',0,1); c.set_font_size(15)
        if f==0: c.move_to(x+4,y+17); c.show_text(s[1])
        if r==7: c.move_to(x+86,y+95); c.show_text(s[0])
        if p!='.' and not (drag and selected==s): glyph(x+50,y+50,p)
        if selected and any(m[:4]==selected+s for m in game.pos['legal']):
            c.set_source_rgba(.06,.22,.17,.42)
            c.arc(x+50,y+50,14 if p=='.' else 45,0,6.284)
            if p=='.': c.fill()
            else: c.set_line_width(7); c.stroke()
    if drag and selected: glyph(*drag,game.pos['board'][selected])
    return surface

modes=['Play with ChatGPT','Stockfish · Beginner','Stockfish · Club','Stockfish · Expert']
def start():
    global Gtk,Gdk,GLib
    import gi
    gi.require_version('Gtk','4.0')
    from gi.repository import Gtk,Gdk,GLib
    if not Gdk.Display.get_default():
        sys.exit('Open a terminal on your Ubuntu desktop and run python3 tempo.py')
    app=Gtk.Application(application_id='local.tempo.Chess')
    def activate(app):
        if app.get_active_window(): app.get_active_window().present()
        else: app.ui=Window(app)
    app.connect('activate',activate)
    app.run([])
    if hasattr(app,'ui'): app.ui.engine.close()

class Window:
    def __init__(self,app):
        self.engine=Engine()
        data=json.loads(save.read_text()) if save.exists() else {}
        self.g=Game(self.engine,data.get('mode',0))
        for m in data.get('moves',[]): self.g.play(m)
        if data: self.g.note=data['note']
        self.win=Gtk.ApplicationWindow(application=app,title='Tempo Chess',default_width=970,default_height=670)
        style=Gtk.CssProvider()
        style.load_from_string("""
        window {background:#f6f4ec; color:#193932; font-family:Sans;}
        .main {padding:22px;}
        .brand {font:bold 30px serif;}
        .turn {font:bold 20px sans-serif;}
        .small {font:bold 11px sans-serif; letter-spacing:1.4px; color:#54776c;}
        .note {background:#e1ebe1; padding:16px; border-radius:14px; font-size:15px;}
        .moves {font:15px monospace; background:#fffef9; padding:12px; border-radius:12px;}
        button {background:#fffef9; color:#193932; border:1px solid #d6ddd5; padding:10px; border-radius:10px;}
        button:hover {background:#dae9de;}
        .primary {background:#1b5144; color:white;}
        .primary:hover {background:#2a6658;}
        """)
        Gtk.StyleContext.add_provider_for_display(self.win.get_display(),style,800)
        main=Gtk.Box(spacing=24);main.add_css_class('main');self.win.set_child(main)
        self.pic=Gtk.Picture(hexpand=True,vexpand=True,can_shrink=True)
        self.pic.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.pic.set_size_request(340,340)
        main.append(self.pic)
        panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,width_request=278)
        main.append(panel)
        def label(text,css):
            w=Gtk.Label(label=text,xalign=0,wrap=True,max_width_chars=28)
            w.add_css_class(css);panel.append(w)
            return w
        def button(row,text,fn):
            w=Gtk.Button(label=text,hexpand=True)
            w.connect('clicked',lambda *_:fn());row.append(w)
            return w
        label('♞  Tempo','brand')
        self.mode=Gtk.DropDown.new_from_strings(modes)
        self.mode.set_selected(self.g.mode);panel.append(self.mode)
        self.mode.connect('notify::selected',self.change)
        self.status=label('','turn')
        label('COACH','small')
        self.note=label('','note')
        row=Gtk.Box(spacing=8);panel.append(row)
        button(row,'↶  Undo',self.undo)
        button(row,'Show hint',self.hint)
        label('MOVES','small')
        self.moves=Gtk.Label(xalign=0,yalign=0,selectable=True)
        self.moves.add_css_class('moves')
        scroll=Gtk.ScrolledWindow(vexpand=True,min_content_height=60)
        scroll.set_child(self.moves);panel.append(scroll)
        adj=scroll.get_vadjustment()
        adj.connect('changed',lambda a:a.set_value(a.get_upper()-a.get_page_size()))
        button(panel,'New game',self.new).add_css_class('primary')
        label(self.engine.version+'  •  LOCAL','small')
        gesture=Gtk.GestureDrag()
        for signal,fn in [('drag-begin',self.begin),('drag-update',self.motion),('drag-end',self.end)]:
            gesture.connect(signal,fn)
        self.pic.add_controller(gesture)
        self.origin=None
        self.refresh()
        GLib.timeout_add(650,self.poll)
        self.win.present()
    def draw(self,drag=None):
        s=paint(self.g,self.selected,self.tip,drag)
        texture=Gdk.MemoryTexture.new(s.get_width(),s.get_height(),Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
            GLib.Bytes.new(bytes(s.get_data())),s.get_stride())
        self.pic.set_paintable(texture)
    def refresh(self):
        self.selected=self.tip=None
        g=self.g
        black=len(g.moves)%2
        result=g.result()
        self.status.set_text(result or (('Stockfish thinking…' if g.mode else 'ChatGPT to move') if black else 'Your move')+(' · Check' if g.pos['check'] else ''))
        note=g.note
        if not result and black and not g.mode: note='Send “your move” in our chat. My reply will appear here.\n\n'+note
        self.note.set_text(note)
        self.moves.set_text('\n'.join(f'{i//2+1:>2}.  {g.labels[i]:<9} '+(g.labels[i+1] if i+1<len(g.labels) else '') for i in range(0,len(g.moves),2)) or 'White       Black')
        g.store()
        self.draw()
    def poll(self):
        g=self.g
        if len(g.moves)%2 and not g.result():
            if g.mode:
                move,_=self.engine.search(g.moves,[0,0,7,20][g.mode])
                g.play(move)
                self.refresh()
            elif reply.exists():
                data=json.loads(reply.read_text())
                reply.unlink()
                if data['moves']==g.moves and data['move'] in g.pos['legal']:
                    g.play(data['move'])
                    g.note=data['note']
                    self.refresh()
        return True
    def change(self,*args):
        self.g.mode=self.mode.get_selected()
        self.refresh()
    def undo(self,single=False):
        self.g.undo()
        self.refresh()
    def new(self):
        self.g=Game(self.engine,self.g.mode)
        self.refresh()
    def hint(self):
        if self.g.result() or len(self.g.moves)%2: return
        self.tip,_=self.engine.search(self.g.moves)
        self.note.set_text(explain(self.g.pos,self.tip))
        self.draw()
    def coords(self,x,y):
        w,h=self.pic.get_width(),self.pic.get_height()
        side=min(w,h)
        return ((x-(w-side)/2)*800/side,(y-(h-side)/2)*800/side)
    def square(self,x,y):
        a,b=self.coords(x,y)
        if 0<=a<800 and 0<=b<800: return squares[int(b//100)*8+int(a//100)]
    def begin(self,gesture,x,y):
        self.origin=None
        if self.g.result() or len(self.g.moves)%2: return
        s=self.square(x,y)
        if not s: return
        self.origin=(x,y)
        if self.g.pos['board'][s].isupper():
            self.selected=s
            self.tip=None
            self.draw()
    def motion(self,gesture,dx,dy):
        if self.origin and self.selected and self.square(*self.origin)==self.selected:
            self.draw(self.coords(self.origin[0]+dx,self.origin[1]+dy))
    def end(self,gesture,dx,dy):
        if not self.origin or not self.selected: return
        s=self.square(self.origin[0]+dx,self.origin[1]+dy)
        self.origin=None
        choices=[m for m in self.g.pos['legal'] if m[:2]==self.selected and m[2:4]==s]
        if len(choices)==1: self.move(choices[0])
        elif choices:
            dialog=Gtk.Dialog(title='Promote pawn',transient_for=self.win,modal=True)
            for i,m in enumerate(choices): dialog.add_button(names[m[-1]].title(),i+1)
            def choose(d,n):
                d.destroy()
                if n>0: self.move(choices[n-1])
                else: self.draw()
            dialog.connect('response',choose);dialog.present()
        else:
            if s!=self.selected: self.selected=None
            self.draw()
    def move(self,m):
        self.g.play(m,True)
        self.refresh()

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=="web-reply":
        save=root/".web-game.json"
        reply=root/".web-reply.json"
        sys.argv[1]="reply"
    if len(sys.argv)==4 and sys.argv[1]=='reply':
        data=json.loads(save.read_text())
        engine=Engine()
        legal=engine.inspect(data['moves'])['legal']
        engine.close()
        if data.get('resigned') or data.get('mode',data.get('level')!='chat') or not len(data['moves'])%2 or sys.argv[2] not in legal:
            sys.exit('Not a legal chat reply')
        tmp=reply.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(moves=data['moves'],move=sys.argv[2],note=sys.argv[3])))
        tmp.replace(reply)
    else: start()
