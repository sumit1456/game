"""Local training regression checks. Uses temporary data only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import web
import tempo
from roadmap import build
from test_review_coach import seed


def test_roadmap():
    entries=[dict(opening='Ruy López') for _ in range(20)]
    def move(j,i=10,**override):
        row=dict(game=j,i=i,played='Nc3',best='Nxe5',phase='Opening',grade='Mistake',
                 context='Piece move',theme='Piece move',before=130,after=10,
                 error=True,loss=11,allowed=[],missed=[],reply='')
        row.update(override)
        return row
    plan=build(entries,[move(0),move(1,14,played='O-O'),move(2,25,before=-300,after=-15,loss=24,
                     phase='Middlegame',best='Bc5+',grade='Blunder')])
    assert plan['sides']['Black']['slips']==1 and plan['sides']['White']['slips']==0
    assert len(plan['repeated'])==1 and plan['repeated'][0]['best']=='Nxe5'
    assert sum(m['minutes'] for m in plan['modules'])==120
    assert {'convert','force','opening'} <= {m['key'] for m in plan['modules']}
    assert not build(entries,[move(6),move(7)])['modules']
    assert not build(entries,[move(j) for j in [0,1,10,11,12,13,14]])['modules']
    assert not build(entries,[move(0,error=False)])['modules']
    assert not build([],[])['modules']
    # Multiple slips in a single game cannot manufacture a repeated opening.
    assert not build(entries,[move(0),move(0,12)])['openings']
    assert not build(entries,[move(0),move(1,11)])['openings']
    assert not build(entries,[move(0,phase='Middlegame'),move(1,phase='Middlegame')])['openings']
    assert plan['openings'][0]['side']=='White'
    assert plan['openings'][0]['games']==2
    # The same topics should change order when only the loss data changes.
    def ranking(pawn,force):
        rows=[move(j,10,context='Pawn move',played='e4',best='Nc3',loss=pawn,
                   phase='Middlegame') for j in range(2)]
        rows.extend(move(j,12,phase='Middlegame',loss=force) for j in range(2))
        rows.append(move(0,14,phase='Middlegame',loss=5))
        return build(entries,rows)['modules']
    first,second=ranking(18,10)
    assert first['key']=='pawn' and first['minutes']>second['minutes']
    assert second['impact']==20 and second['peak']==10
    assert ranking(10,18)[0]['key']=='force'
    quiet=build(entries,[move(0,best='e4'),move(1,best='e4')])
    assert all(m['key']!='pawn' for m in quiet['modules'])
    engine=tempo.Engine()
    try:
        with TemporaryDirectory() as temp, patch.object(web,'FILE',Path(temp)/'s.json'):
            s=web.Session(engine)
            seed(s)
            def review():
                data=s.action(dict(op='patterns',training=True,limit=5,details=True))
                while 'report' not in data:
                    assert 'error' not in data,data
                    data=s.action(dict(op='patterns',id=data['id'],done=data['done']))
                return data
            first=review()
            with patch.object(s,'saved_analysis',side_effect=AssertionError('cache miss')):
                second=review()
            assert first['report']['roadmap']==second['report']['roadmap']
            assert not s.study.read('review',[])
            mod=next(m for m in second['report']['roadmap']['modules'] if m['key']=='defend')
            m=mod['examples'][0]
            assert 'error' in s.action(dict(op='reviewCoach',id=second['id'],position=[-1,2]))
            puzzle=s.action(dict(op='reviewCoach',id=second['id'],position=[m['game'],m['i']]))
            assert puzzle['black']
            def play(pos,move):
                return s.action(dict(op='reviewCoach',id=second['id'],branch=pos['branch'],move=move))
            live=s.game.pos['fen']
            assert 'error' in play(puzzle,'reply')
            assert 'error' in play(puzzle,'a1a8')
            assert 'error' in s.action(dict(op='reviewCoach',id=second['id'],branch='old',move='reply'))
            good=play(puzzle,puzzle['steps'][0]['move'])
            assert good['grade']=='Best' and good['replyDue'] and good['steps']==[]
            assert 'error' in play(good,good['legal'][0])
            manual=s.action(dict(op='reviewCoach',id=second['id'],branch=good['branch'],move=good['legal'][0],manual=True))
            assert manual['blackTurn'] and not manual['replyDue'] and manual['steps']
            reply=play(good,'reply')
            assert not reply['replyDue'] and reply['steps']
            follow=play(reply,reply['steps'][0]['move'])
            assert follow['grade']=='Best'
            bad=play(puzzle,puzzle['original'])
            assert bad['grade']!='Best' and bad['score']>90000
            end=play(bad,'reply')
            assert end['result']=='White wins by checkmate' and end['score']==100000
            assert 'error' in play(end,'reply')
            assert s.game.pos['fen']==live
            pos=puzzle
            for step in puzzle['steps']:
                assert step['move'] in pos['legal']
                pos=step
    finally:
        engine.close()


if __name__=='__main__':
    test_roadmap()
    print('Roadmap checks passed')
