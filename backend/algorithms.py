"""
ParallelLab algorithm implementations and benchmark instrumentation.

All timings are real measurements. Parallel end-to-end time includes process
pool startup, task dispatch, serialization, result collection and aggregation.
Worker timings measure computation inside each worker.
"""
import heapq
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor


def generate_dataset(size=500_000, seed=42):
    rng = random.Random(seed)
    data = [rng.randint(0, 1_000_000) for _ in range(size)]
    target = -1
    for i in range(0, size, 5000):
        data[i] = target
    return data, target


def get_dataset_preview(data, limit=20):
    return data[:limit]


def divide_data(data, workers):
    if workers < 1:
        raise ValueError("Workers must be at least 1")
    if not data:
        return []
    # Distribute remainder across early chunks: sizes differ by at most one.
    base, remainder = divmod(len(data), workers)
    chunks, start = [], 0
    for worker_index in range(workers):
        size = base + (1 if worker_index < remainder else 0)
        if size == 0:
            continue
        chunks.append((start, data[start:start + size]))
        start += size
    return chunks


# -------------------- MERGE SORT --------------------

def merge(left, right):
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i]); i += 1
        else:
            result.append(right[j]); j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def merge_sort(data):
    if len(data) <= 1:
        return data
    middle = len(data) // 2
    return merge(merge_sort(data[:middle]), merge_sort(data[middle:]))


def _timed_sort_worker(task):
    worker_id, start_index, chunk = task
    started = time.perf_counter()
    result = merge_sort(chunk)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return result, {
        "worker": worker_id,
        "start_index": start_index,
        "elements": len(chunk),
        "compute_time_ms": elapsed_ms
    }


def parallel_merge_sort(data, workers):
    chunks = divide_data(data, workers)
    if not chunks:
        return [], [], 0.0

    tasks = [(i + 1, start, chunk) for i, (start, chunk) in enumerate(chunks)]
    with ProcessPoolExecutor(max_workers=workers) as executor:
        worker_results = list(executor.map(_timed_sort_worker, tasks))

    sorted_chunks = [item[0] for item in worker_results]
    worker_stats = [item[1] for item in worker_results]

    merge_started = time.perf_counter()
    result = list(heapq.merge(*sorted_chunks))
    merge_ms = (time.perf_counter() - merge_started) * 1000
    return result, worker_stats, merge_ms


# -------------------- SEARCHING --------------------

def linear_search(data, target):
    return [index for index, value in enumerate(data) if value == target]


def _linear_search_worker(task):
    worker_id, start_index, chunk, target = task
    started = time.perf_counter()
    positions = [
        start_index + index
        for index, value in enumerate(chunk)
        if value == target
    ]
    elapsed_ms = (time.perf_counter() - started) * 1000
    return positions, {
        "worker": worker_id,
        "start_index": start_index,
        "elements": len(chunk),
        "compute_time_ms": elapsed_ms
    }


def parallel_linear_search(data, target, workers):
    chunks = divide_data(data, workers)
    tasks = [
        (i + 1, start, chunk, target)
        for i, (start, chunk) in enumerate(chunks)
    ]
    with ProcessPoolExecutor(max_workers=workers) as executor:
        worker_results = list(executor.map(_linear_search_worker, tasks))
    positions = sorted(index for result, _ in worker_results for index in result)
    stats = [item[1] for item in worker_results]
    return positions, stats


def binary_search_range(data, target):
    low, high = 0, len(data)
    while low < high:
        middle = (low + high) // 2
        if data[middle] < target:
            low = middle + 1
        else:
            high = middle
    first = low
    if first == len(data) or data[first] != target:
        return []
    low, high = first, len(data)
    while low < high:
        middle = (low + high) // 2
        if data[middle] <= target:
            low = middle + 1
        else:
            high = middle
    return list(range(first, low))


def sequential_binary_search(data, target):
    return binary_search_range(data, target)


def _binary_search_worker(task):
    worker_id, start_index, chunk, target = task
    started = time.perf_counter()
    local_positions = binary_search_range(chunk, target)
    positions = [start_index + index for index in local_positions]
    elapsed_ms = (time.perf_counter() - started) * 1000
    return positions, {
        "worker": worker_id,
        "start_index": start_index,
        "elements": len(chunk),
        "compute_time_ms": elapsed_ms
    }


def parallel_binary_search(data, target, workers):
    chunks = divide_data(data, workers)
    tasks = [
        (i + 1, start, chunk, target)
        for i, (start, chunk) in enumerate(chunks)
    ]
    with ProcessPoolExecutor(max_workers=workers) as executor:
        worker_results = list(executor.map(_binary_search_worker, tasks))
    positions = sorted(index for result, _ in worker_results for index in result)
    stats = [item[1] for item in worker_results]
    return positions, stats


# -------------------- BENCHMARK HELPERS --------------------

def _median(values):
    return statistics.median(values) if values else 0.0


def _median_worker_stats(worker_stats_runs):
    if not worker_stats_runs:
        return []
    worker_count = len(worker_stats_runs[0])
    combined = []
    for index in range(worker_count):
        sample = [run[index] for run in worker_stats_runs if len(run) > index]
        if not sample:
            continue
        combined.append({
            "worker": sample[0]["worker"],
            "start_index": sample[0]["start_index"],
            "elements": sample[0]["elements"],
            "compute_time_ms": _median([item["compute_time_ms"] for item in sample])
        })
    return combined


def _load_balance(worker_stats):
    if not worker_stats:
        return 0.0
    times = [item["compute_time_ms"] for item in worker_stats]
    maximum = max(times)
    average = statistics.mean(times)
    return (average / maximum * 100) if maximum > 0 else 0.0


def _coordination_overhead(total_ms, worker_stats, merge_ms=0.0):
    # Approximation: elapsed end-to-end time not explained by the slowest
    # worker's computation or the separately timed final merge.
    slowest_worker = max(
        (item["compute_time_ms"] for item in worker_stats),
        default=0.0
    )
    return max(0.0, total_ms - slowest_worker - merge_ms)


def _metrics(sequential_ms, parallel_ms, workers, worker_stats, merge_ms=0.0):
    speedup = sequential_ms / parallel_ms if parallel_ms > 0 else 0.0
    return {
        "sequential_time_ms": round(sequential_ms, 3),
        "parallel_time_ms": round(parallel_ms, 3),
        "speedup": round(speedup, 3),
        "efficiency_percent": round(speedup / workers * 100, 2) if workers else 0.0,
        "load_balance_percent": round(_load_balance(worker_stats), 2),
        "coordination_overhead_ms": round(
            _coordination_overhead(parallel_ms, worker_stats, merge_ms), 3
        ),
        "merge_time_ms": round(merge_ms, 3)
    }


def benchmark_sort(data, workers, repetitions=3):
    sequential_times, parallel_times, merge_times = [], [], []
    sequential_result = parallel_result = None
    worker_stats_runs = []

    for _ in range(repetitions):
        started = time.perf_counter()
        sequential_result = merge_sort(data)
        sequential_times.append((time.perf_counter() - started) * 1000)

        started = time.perf_counter()
        parallel_result, worker_stats, merge_ms = parallel_merge_sort(data, workers)
        worker_stats_runs.append(worker_stats)
        parallel_times.append((time.perf_counter() - started) * 1000)
        merge_times.append(merge_ms)

    median_worker_stats = _median_worker_stats(worker_stats_runs)
    sequential_median = _median(sequential_times)
    parallel_median = _median(parallel_times)
    merge_median = _median(merge_times)
    correct = sequential_result == parallel_result and all(
        parallel_result[i] <= parallel_result[i + 1]
        for i in range(len(parallel_result) - 1)
    )

    metrics = _metrics(
        sequential_median, parallel_median, workers,
        median_worker_stats, merge_median
    )
    return {
        "algorithm": "Parallel Chunk Merge Sort",
        "correct": correct,
        "dataset_size": len(data),
        "workers": workers,
        "repetitions": repetitions,
        "metrics": metrics,
        "worker_stats": median_worker_stats,
        "sorted_preview": parallel_result[:20],
        "sorted_end_preview": parallel_result[-20:]
    }


def benchmark_search(data, target, workers, method, repetitions=3):
    if method == "linear":
        search_data = data
        sequential_function = lambda: linear_search(search_data, target)
        parallel_function = lambda: parallel_linear_search(search_data, target, workers)
        algorithm = "Linear Search"
    elif method == "binary":
        # Sorting/preparation is deliberately excluded from both search timings.
        search_data = sorted(data)
        sequential_function = lambda: sequential_binary_search(search_data, target)
        parallel_function = lambda: parallel_binary_search(search_data, target, workers)
        algorithm = "Chunked Binary Search"
    else:
        raise ValueError("Method must be linear or binary")

    sequential_times, parallel_times = [], []
    sequential_result = parallel_result = None
    worker_stats_runs = []

    for _ in range(repetitions):
        started = time.perf_counter()
        sequential_result = sequential_function()
        sequential_times.append((time.perf_counter() - started) * 1000)

        started = time.perf_counter()
        parallel_result, worker_stats = parallel_function()
        worker_stats_runs.append(worker_stats)
        parallel_times.append((time.perf_counter() - started) * 1000)

    median_worker_stats = _median_worker_stats(worker_stats_runs)
    sequential_median = _median(sequential_times)
    parallel_median = _median(parallel_times)
    correct = sequential_result == parallel_result
    metrics = _metrics(
        sequential_median, parallel_median, workers, median_worker_stats
    )

    return {
        "algorithm": algorithm,
        "correct": correct,
        "dataset_size": len(data),
        "target": target,
        "occurrences": len(parallel_result),
        "workers": workers,
        "repetitions": repetitions,
        "metrics": metrics,
        "worker_stats": median_worker_stats,
        "positions_preview": parallel_result[:20],
        "preprocessing_note": (
            "Binary-search dataset sorting is performed before timing; "
            "only the search operation is benchmarked."
            if method == "binary" else None
        )
    }
