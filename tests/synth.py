"""Synthetic snapshot generator: fresh simulated weeks with known outcomes,
built from the archetypes the competition rules describe (growers, spikes,
faders, flats, launches, late risers), to validate the forecaster on unseen draws.

Also provides the malformed daily_visits case generators used by
test_regressions.py: established games with differing-length series, and
series containing None entries. Importing this module runs nothing; the
simulated-week report only runs under ``python3 tests/synth.py``."""
import json, math, random, subprocess, sys, os

ENTRY='/home/hatch/workspace/makefun-hunt/undervisited-radar-entry/main.py'
OUTDIR='/tmp/radar/localtest/synth'
os.makedirs(OUTDIR, exist_ok=True)

def score_picks(picks, truth):
    T=set(truth)
    if not picks: return 1.0 if len(T)==0 else 0.0
    gain=sum(1/math.log2(i+2) for i,p in enumerate(picks) if p in T)
    n=max(len(picks), min(len(T),10))
    ideal=sum(1/math.log2(i+2) for i in range(n))
    return gain/ideal

def gen_week(seed, kind):
    rng=random.Random(seed)
    drift={'dead':0.87,'quiet':0.99,'normal':1.06,'viral':1.35}[kind]
    fut_factor={'dead':0.25,'quiet':0.7,'normal':1.0,'viral':1.6}[kind]
    games=[]; truth=[]
    gid=0
    def nid():
        nonlocal gid; gid+=1; return f'g{gid}'
    # established games
    for _ in range(100):
        visits=rng.randint(30000, 500000)
        base=visits/rng.randint(200,900)
        daily=[max(0,round(base*(1+(drift-1)*t/13)*rng.uniform(0.8,1.2))) for t in range(14)]
        games.append(dict(id=nid(), name='Est Game', creator='creator1', visits=visits,
            favorites=int(visits*rng.uniform(0.02,0.08)), avg_session_min=round(rng.uniform(5,20),1),
            days_since_release=rng.randint(100,900), daily_visits=daily))
    # eligible games by archetype
    for _ in range(200):
        arch=rng.choices(['grower','spike','fader','flat','launch','late'],
                         weights=[9,15,10,51,10,5])[0]
        age=rng.randint(1,400)
        if arch=='grower':
            L0=rng.uniform(30,600); r=rng.uniform(0.06,0.22); D=rng.randint(3,20)
            daily=[max(0,round(L0*math.exp(r*t)*rng.uniform(0.85,1.15))) for t in range(14)]
            visits=int(sum(daily)*rng.uniform(1.0,1.5))
            Lc=daily[-1]
            fut=sum(Lc*math.exp(r*min(t,D))*rng.uniform(0.9,1.1) if t<D else Lc*math.exp(r*D) for t in range(30))*fut_factor
            fav=rng.uniform(0.04,0.12); sess=rng.uniform(10,25)
        elif arch=='spike':
            base=rng.uniform(50,300)
            daily=[max(0,round(base*rng.uniform(0.8,1.2))) for _ in range(14)]
            sp=rng.randint(5,13); daily[sp]=round(base*rng.uniform(10,40))
            for t in range(sp+1,14): daily[t]=max(round(base), round(daily[t-1]*0.55))
            visits=int(sum(daily)); fut=30*base; fav=rng.uniform(0.01,0.06); sess=rng.uniform(4,18)
        elif arch=='fader':
            peak=rng.uniform(300,1500)
            daily=[max(0,round(peak*math.exp(-0.25*(13-t))*rng.uniform(0.85,1.15))) if t>=7 else max(0,round(peak*0.3*rng.uniform(0.8,1.2))) for t in range(14)]
            visits=int(sum(daily)*1.2); fut=sum(max(0,round(daily[-1]*math.exp(-0.2*t))) for t in range(30)); fav=rng.uniform(0.02,0.07); sess=rng.uniform(5,18)
        elif arch=='flat':
            base=rng.uniform(30,1500)
            daily=[max(0,round(base*rng.uniform(0.85,1.15))) for _ in range(14)]
            visits=int(sum(daily)*rng.uniform(1.0,8.0)); fut=30*base; fav=rng.uniform(0.01,0.09); sess=rng.uniform(4,25)
        elif arch=='launch':
            age=rng.randint(1,5); nd=age
            L0=rng.uniform(150,1200); r=rng.uniform(0.1,0.3); D=rng.randint(3,25)
            daily=[0]*(14-nd)+[max(0,round(L0*math.exp(r*t)*rng.uniform(0.85,1.15))) for t in range(nd)]
            visits=int(sum(daily)); fut=sum(L0*math.exp(r*min(t+nd,D)) if t<D else L0*math.exp(r*D) for t in range(30))
            fav=rng.uniform(0.03,0.12); sess=rng.uniform(5,30)
        else: # late riser
            base=rng.uniform(50,800)
            daily=[max(0,round(base*rng.uniform(0.85,1.15))) for _ in range(14)]
            visits=int(sum(daily)*rng.uniform(1.0,3.0)); start=rng.randint(3,25); r=rng.uniform(0.15,0.3)
            fut=sum(base*math.exp(r*max(0,t-start)) if t>=start else base for t in range(30))*fut_factor
            fav=rng.uniform(0.05,0.12); sess=rng.uniform(12,28)
        # apply week drift trend to daily
        daily=[max(0,round(v*(1+(drift-1)*t/13))) for t,v in enumerate(daily)]
        visits=max(1,int(sum(daily)*rng.uniform(0.9,1.1))) if arch not in ('grower','flat','late') else visits
        visits=min(visits, 24999)
        g=dict(id=nid(), name='Game', creator='creator2', visits=visits,
               favorites=int(visits*fav), avg_session_min=round(sess,1),
               days_since_release=age, daily_visits=daily)
        games.append(g)
        if visits + fut >= 100000:
            truth.append(g['id'])
    rng.shuffle(games)
    snap={'snapshot_date':'2026-11-15','games':games}
    return snap, truth

def established_game(game_id, daily, visits=60000):
    """One established (over-threshold) game with a given daily series."""
    return dict(id=game_id, name='Established Game', creator='creator1',
                visits=visits, favorites=3000, avg_session_min=12.0,
                days_since_release=300, daily_visits=list(daily))

def differing_lengths_games():
    """Established games whose daily_visits series have different lengths.

    The long series comes first on purpose: code that takes the window
    length from the first pooled game indexes the 4-day series out to
    day 14 and raises IndexError. Both series are flat 100s, so a correct
    drift over the shared 4-day window is exactly 1.0.
    """
    return [established_game('long', [100] * 14),
            established_game('short', [100] * 4)]

def differing_lengths_snapshot():
    """Full snapshot mixing differing-length established series and one
    eligible grower; a correct entry ranks it instead of crashing."""
    grower = dict(id='grower', name='Grower', creator='creator2', visits=9000,
                  favorites=900, avg_session_min=18.0, days_since_release=60,
                  daily_visits=[100, 120, 145, 175, 210, 250, 300,
                                360, 430, 515, 620, 740, 890, 1070])
    return {'games': [established_game('long', [100 + 5 * t for t in range(14)]),
                      established_game('short', [120, 125, 130]),
                      grower]}

def none_entry_game():
    """Eligible game with None gaps inside daily_visits.

    Code that converts values with float(v) raises TypeError on the first
    None. Read as 0 (the drift path's convention), the surviving last
    three nonzero values are 100, 120, 140, so the level is 120.0.
    """
    return dict(id='gappy', name='Gappy Game', creator='creator2', visits=5000,
                favorites=400, avg_session_min=15.0, days_since_release=90,
                daily_visits=[None, 80, None, 90, None, 100, 120, 140])

def all_none_snapshot():
    """Snapshot whose only eligible game has an all-None daily series;
    a correct entry ranks it to an empty list instead of crashing."""
    blank = dict(id='blank', name='Blank Game', creator='creator2', visits=4000,
                 favorites=100, avg_session_min=9.0, days_since_release=45,
                 daily_visits=[None] * 14)
    return {'games': [established_game('steady', [200] * 14), blank]}

RANGES={'quiet':(2,4),'normal':(4,8),'viral':(11,18),'dead':(0,0)}
def gen_week_accepted(seed, kind):
    for attempt in range(200):
        snap, truth=gen_week(seed*1000+attempt, kind)
        lo,hi=RANGES[kind]
        if lo<=len(truth)<=hi:
            return snap, truth
    return snap, truth

def main():
    results=[]
    for seed, kind in [(11,'quiet'),(12,'quiet'),(13,'normal'),(14,'viral'),(15,'viral'),(16,'dead'),(17,'normal'),(18,'viral')]:
        snap, truth=gen_week_accepted(seed, kind)
        inp=f'{OUTDIR}/s{seed}.in'; ans=f'{OUTDIR}/s{seed}.out'
        json.dump(snap, open(inp,'w'))
        r=subprocess.run([sys.executable, ENTRY, inp, ans], capture_output=True, text=True)
        assert r.returncode==0, r.stderr
        picks=json.load(open(ans))['ranked']
        s=score_picks(picks, truth)
        results.append(s)
        print(f"seed {seed} {kind:6s} truth={len(truth):2d} picks={len(picks):2d} correct={sum(1 for p in picks if p in truth)} score={s:.3f}")
    print(f"synthetic mean score {sum(results)/len(results):.3f}  (dead-week empty check: see seed 16)")

if __name__=='__main__':
    main()
