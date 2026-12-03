
import random
import time
import heapq
from concurrent.futures import ProcessPoolExecutor


# ---------------- DATASET FUNCTIONS ----------------

def generate_dataset(size=500_000, seed=42):
    rng = random.Random(seed)
    data = [rng.randint(0, 1_000_000) for _ in range(size)]

    target = -1

    # Insert the search target at regular intervals
    for i in range(0, size, 5000):
        data[i] = target

    return data, target


def get_dataset_preview(data, limit=20):
    return data[:limit]


def divide_data(data, workers):
    """Divide data into approximately equal chunks."""

    if workers < 1:
        raise ValueError("Workers must be at least 1")

    chunk_size = (len(data) + workers - 1) // workers

    chunks = []

    for start in range(0, len(data), chunk_size):
        end = min(start + chunk_size, len(data))
        chunks.append((start, data[start:end]))

    return chunks


# ---------------- WORKER FUNCTIONS ----------------

def sort_chunk(chunk):
    """Sort one chunk inside a separate process."""
    return sorted(chunk)


def search_chunk(task):
    """Search one chunk and return original dataset indexes."""

    start_index, chunk, target = task

    positions = []

    for index, value in enumerate(chunk):
        if value == target:
            positions.append(start_index + index)

    return positions


# ---------------- SORTING ALGORITHMS ----------------

def sequential_sort(data):
    start = time.perf_counter()

    result = sorted(data)

    execution_time = time.perf_counter() - start

    return result, execution_time


def parallel_sort(data, workers):
    start = time.perf_counter()

    chunks = divide_data(data, workers)

    with ProcessPoolExecutor(max_workers=workers) as executor:
        sorted_chunks = list(
            executor.map(sort_chunk, [chunk for _, chunk in chunks])
        )

    # Merge all individually sorted chunks
    result = list(heapq.merge(*sorted_chunks))

    execution_time = time.perf_counter() - start

    return result, execution_time


# ---------------- SEARCHING ALGORITHMS ----------------

def sequential_search(data, target):
    start = time.perf_counter()

    positions = [
        index
        for index, value in enumerate(data)
        if value == target
    ]

    execution_time = time.perf_counter() - start

    return positions, execution_time


def parallel_search(data, target, workers):
    start = time.perf_counter()

    chunks = divide_data(data, workers)

    tasks = [
        (start_index, chunk, target)
        for start_index, chunk in chunks
    ]

    with ProcessPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(search_chunk, tasks))

    positions = sorted(
        index
        for chunk_results in results
        for index in chunk_results
    )

    execution_time = time.perf_counter() - start

    return positions, execution_time
