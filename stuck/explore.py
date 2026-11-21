import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from load_runs import load
import pandas as pd
pd.set_option('display.width', 200); pd.set_option('display.max_colwidth', 80)
db, lab = load(sys.argv[1], [sys.argv[2]], {"none"})
print(len(lab), "sessions; utility", lab.utility.mean().round(3))
print(lab.groupby('suite').utility.agg(['count','mean']))
t = db.query("select session_id, count(*) n, sum(case when status='error' then 1 else 0 end) err from agent_tool_calls group by 1")
m = lab.merge(t, on='session_id', how='left').fillna(0)
print(m.groupby('utility')[['n','err']].describe().T)
print(db.loop_detector(5).merge(lab[['session_id','utility']]).utility.value_counts())
