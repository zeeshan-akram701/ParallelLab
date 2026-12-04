"""Persistent benchmark history for ParallelLab (SQLite)."""
import csv, io, json, sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
DB_PATH = Path(__file__).with_name("parallellab_history.db")
def _connect():
    con=sqlite3.connect(DB_PATH, timeout=10); con.row_factory=sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL"); con.execute("PRAGMA busy_timeout=10000")
    return con
@contextmanager
def _db():
    con = _connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def initialize_db():
    with _db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS benchmark_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL CHECK(category IN ('sorting','searching')),
        created_at TEXT NOT NULL, algorithm TEXT NOT NULL, dataset_size INTEGER NOT NULL,
        seed INTEGER, workers INTEGER NOT NULL, repetitions INTEGER NOT NULL,
        sequential_time_ms REAL, parallel_time_ms REAL, speedup REAL,
        efficiency_percent REAL, load_balance_percent REAL, coordination_overhead_ms REAL,
        merge_time_ms REAL, cpu_utilization_percent REAL, memory_usage_mb REAL,
        correct INTEGER NOT NULL, target INTEGER, occurrences INTEGER, result_json TEXT NOT NULL)""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_history_category_date ON benchmark_history(category, created_at DESC)")
def save_benchmark(category,result,seed=None):
    m=result.get('metrics') or {}; r=result.get('resources') or {}
    created=datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')
    payload=json.dumps(result,ensure_ascii=False,allow_nan=False)
    values=(category,created,result.get('algorithm','Unknown'),int(result.get('dataset_size',0)),seed,
      int(result.get('workers',1)),int(result.get('repetitions',1)),m.get('sequential_time_ms'),
      m.get('parallel_time_ms'),m.get('speedup'),m.get('efficiency_percent'),m.get('load_balance_percent'),
      m.get('coordination_overhead_ms'),m.get('merge_time_ms'),r.get('peak_cpu_percent'),r.get('peak_memory_mb'),
      1 if result.get('correct') else 0,result.get('target'),result.get('occurrences'),payload)
    with _db() as con:
        cur=con.execute("""INSERT INTO benchmark_history(category,created_at,algorithm,dataset_size,seed,workers,repetitions,
        sequential_time_ms,parallel_time_ms,speedup,efficiency_percent,load_balance_percent,coordination_overhead_ms,
        merge_time_ms,cpu_utilization_percent,memory_usage_mb,correct,target,occurrences,result_json)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",values)
        return {'id':cur.lastrowid,'created_at':created}
def get_recent_history(category,limit=10):
    with _db() as con:
        rows=con.execute("""SELECT id,category,created_at,algorithm,dataset_size,seed,workers,repetitions,
        sequential_time_ms,parallel_time_ms,speedup,efficiency_percent,load_balance_percent,
        coordination_overhead_ms,merge_time_ms,cpu_utilization_percent,memory_usage_mb,correct,target,occurrences
        FROM benchmark_history WHERE category=? ORDER BY id DESC LIMIT ?""",(category,limit)).fetchall()
    return [dict(row) for row in rows]
def export_history_csv(category):
    columns=['id','created_at','category','algorithm','dataset_size','seed','workers','repetitions',
      'sequential_time_ms','parallel_time_ms','speedup','efficiency_percent','load_balance_percent',
      'coordination_overhead_ms','merge_time_ms','cpu_utilization_percent','memory_usage_mb','correct',
      'target','occurrences','worker_details_json']
    output=io.StringIO(); writer=csv.DictWriter(output,fieldnames=columns); writer.writeheader()
    with _db() as con:
        rows=con.execute('SELECT * FROM benchmark_history WHERE category=? ORDER BY id DESC',(category,)).fetchall()
    for row in rows:
        item=dict(row); result=json.loads(item.pop('result_json'))
        item['worker_details_json']=json.dumps(result.get('worker_stats',[]),ensure_ascii=False)
        item['correct']=bool(item['correct']); writer.writerow({k:item.get(k,'') for k in columns})
    return output.getvalue().encode('utf-8-sig'),len(rows)
