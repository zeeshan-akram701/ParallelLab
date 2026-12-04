# ParallelLab — Parallel Sorting and Searching System

ParallelLab is a Flask + Python multiprocessing dashboard for comparing sequential and parallel sorting/searching algorithms using real benchmark measurements.

## Features

- Reproducible random dataset generation (default seed: `42`).
- Sequential Merge Sort vs parallel chunk Merge Sort.
- Sequential vs parallel Linear Search.
- Sequential vs parallel chunked Binary Search.
- Configurable worker count and 3/5 benchmark repetitions.
- Correctness verification by comparing full algorithm outputs.
- Median sequential and parallel execution times.
- Speedup and parallel efficiency.
- Worker-level workload sizes and median computation times.
- Load-balance efficiency.
- Estimated coordination overhead and separately measured final merge time.
- Peak sampled CPU and memory usage for the Flask process and active worker processes.
- Worker and overhead charts.
- Export of the latest benchmark and worker measurements to CSV.

## Project structure

```text
ParallelLab/
├── backend/
│   ├── app.py
│   ├── algorithms.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── results/
└── README.md
```

## Run on Windows

Open PowerShell in the project folder:

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

If PowerShell blocks activation, run this once in that terminal and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Open this address in your browser:

```text
http://127.0.0.1:5000
```

Keep the Flask terminal open while using the dashboard. Chart.js is loaded from a CDN, so the browser needs internet access for charts. Benchmarking and CSV export work independently of Chart.js.

## Benchmark methodology

- The same generated dataset is used for sequential and parallel versions.
- The selected number of workers is used for parallel execution.
- Each benchmark is repeated; the dashboard reports the median elapsed time.
- Parallel end-to-end time includes process-pool startup, task dispatch, serialization, worker execution, result collection and aggregation.
- Sorting's final merge is timed separately and is still included in total parallel time.
- Worker computation times are measured inside the worker process and reported as the median for each worker across repetitions.
- Correctness is checked by comparing the complete sequential and parallel results.
- For Binary Search, the source dataset is sorted before timing either search implementation. Sorting/preparation time is excluded from both search timings. The reported positions refer to the sorted array.
- The binary-search parallel implementation searches independently sorted chunks. It is a chunked binary-search approach, not a claim of a single globally coordinated binary-search algorithm.

## Metrics and interpretation

**Speedup**

`Speedup = Sequential median time / Parallel median time`

- Greater than 1: parallel was faster in this experiment.
- Equal to 1: both took approximately the same time.
- Less than 1: sequential was faster.

**Parallel efficiency**

`Efficiency (%) = Speedup / Worker count × 100`

This compares observed speedup with the ideal linear speedup. It can be below 100%, and may exceed 100% in unusual measurements due to noise or algorithmic/cache effects.

**Load-balance efficiency**

`Load balance (%) = Average worker computation time / Slowest worker computation time × 100`

A value near 100% indicates that measured worker computation times were similar. This metric describes computation-time balance, not just equal chunk sizes.

**Estimated coordination overhead**

`Estimated overhead = max(0, Parallel median time − slowest median worker time − median final merge time)`

This is an estimate of time not explained by the slowest worker computation and separately measured merge. It may include process startup, scheduling, dispatch, serialization, waiting and result collection. It is not network latency and should not be interpreted as a precise measurement of serialization alone.

**Resource utilization**

- CPU: peak sampled CPU usage of the Flask process and active child processes, normalized to total logical CPU capacity.
- Memory: peak sampled resident memory (RSS) of the Flask process plus active child processes.
- Sampling is periodic, so very short benchmarks may have few samples and may not capture the absolute peak.

## Important experimental limitations

- Python multiprocessing has non-trivial startup and data-transfer overhead, particularly on Windows.
- A parallel run can be slower than its sequential counterpart, especially for small datasets or lightweight search tasks. This is a valid result, not a failure.
- The sorting algorithm parallelizes chunk sorting, then performs a final merge in the parent process.
- Worker timing rows report the median worker computation time across repetitions. Resource readings are peak samples over the benchmark request.
- Run several dataset sizes and worker counts, and record the actual results in the project report. Do not fabricate or manually adjust measurements.

## Suggested experiments for the report

1. Keep the seed fixed and compare dataset sizes such as 10,000, 100,000, 500,000 and 1,000,000.
2. For each dataset size, test 1, 2, 4 and 8 workers where available.
3. Keep the repetition count fixed (preferably 3 or 5) for comparisons.
4. Record execution time, speedup, efficiency, load balance, coordination overhead, CPU and memory.
5. Discuss why the best worker count may differ by algorithm and dataset size.
6. Export each final run as CSV and use those real results in the report.

## API endpoints

- `GET /api/health` — backend health.
- `GET /api/system-info` — CPU, platform, Python and memory information.
- `POST /api/dataset` — generate a dataset.
- `POST /api/sort` — benchmark sequential and parallel Merge Sort.
- `POST /api/search` — benchmark Linear or Binary Search.

Example dataset request body:

```json
{
  "size": 100000,
  "seed": 42
}
```

Example sorting request body:

```json
{
  "workers": 4,
  "repetitions": 3
}
```

Example searching request body:

```json
{
  "workers": 4,
  "repetitions": 3,
  "method": "linear",
  "target": -1
}
```

## Persistent benchmark history

ParallelLab stores completed sorting and searching benchmark runs in a local SQLite database:

- Database file: `backend/parallellab_history.db`
- Storage module: `backend/history_store.py`
- The database is created automatically when the Flask backend starts.
- Every completed sorting/searching benchmark is saved, including dataset size, seed, worker count, repetitions, sequential/parallel times, speedup, efficiency, load-balance percentage, estimated coordination overhead, merge time (sorting), CPU/memory readings, correctness, search target/occurrences, and worker details.
- The dashboard displays the latest 10 records in separate Sorting Results History and Searching Results History sections.
- The CSV buttons export **all saved records** for that category, not just the 10 displayed rows. Worker-level details are included in a JSON column in the CSV.

The SQLite file persists when the Flask server is stopped or restarted. Keep `parallellab_history.db` if you want to preserve history; back it up before moving or deleting the project. The database is generated at runtime and is not included in the source ZIP.

History API endpoints:

- `GET /api/history/sorting` — latest 10 sorting records.
- `GET /api/history/searching` — latest 10 searching records.
- `GET /api/history/sorting/csv` — download all sorting history.
- `GET /api/history/searching/csv` — download all searching history.
