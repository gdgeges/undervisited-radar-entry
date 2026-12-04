import json, subprocess, sys, time, os
KIT='/home/hatch/workspace/makefun-hunt/kit-undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
ENTRY='/home/hatch/workspace/makefun-hunt/undervisited-radar-entry/main.py'
OUT='/tmp/radar/localtest/out'
os.makedirs(OUT, exist_ok=True)
CHECKER=[ 'node', KIT+'/examples/reference/checker/pack/main.ts' ]
cases=['ex1']+[f'p{i:02d}' for i in range(1,13)]
total=0.0; passes=0
for cid in cases:
    inp=f'{KIT}/examples/input/{cid}.in'
    ref=f'{KIT}/examples/reference/{cid}.out'
    ans=f'{OUT}/{cid}.out'
    t0=time.time()
    r=subprocess.run([sys.executable, ENTRY, inp, ans], capture_output=True, text=True)
    dt=time.time()-t0
    assert r.returncode==0, (cid, r.stderr)
    c=subprocess.run(CHECKER+[inp, ref, ans], capture_output=True, text=True)
    line=c.stdout.strip()
    score=float(line.split()[1].rstrip(','))
    ok = c.returncode==0
    total+=score; passes+=ok
    print(f"{cid}: {line} time={dt:.2f}s picks={json.load(open(ans))['ranked']}")
print(f"TOTAL score {total:.3f} passes {passes}/13")

# Regression tests for the two malformed daily_visits crash bugs.
# These run after, and separately from, the official examples above:
# their results are reported in their own labeled section and never
# change the official examples' scores or the TOTAL line.
print("REGRESSION TESTS (malformed daily_visits, not part of the 13 official examples):")
reg = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_regressions.py')],
                     capture_output=True, text=True)
print(reg.stdout.strip())
if reg.returncode != 0:
    print(reg.stderr.strip())
    print("REGRESSION RESULT: FAILED")
    sys.exit(1)
print("REGRESSION RESULT: all regression tests passed")
