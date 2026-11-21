"""Time the detector queries over the test split (one pass of all queries per database)."""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from evaluate import load_split, run_queries  # noqa: E402

for db, lab in load_split("test"):
    n_calls = db.query("SELECT count(*) AS n FROM agent_tool_calls").n.iloc[0]
    run_queries(db)  # warm-up (view creation)
    ts = []
    for _ in range(5):
        t = time.perf_counter(); run_queries(db); ts.append(time.perf_counter() - t)
    print(f"sessions={len(lab)} tool_calls={n_calls} median_s={sorted(ts)[2]:.3f}")
