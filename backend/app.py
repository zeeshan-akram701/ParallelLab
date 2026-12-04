from flask import Flask, jsonify, request, send_from_directory
import os
import platform
import sys
import threading
import time

import psutil

from algorithms import (
    generate_dataset,
    get_dataset_preview,
    benchmark_sort,
    benchmark_search
)
from history_store import initialize_db, save_benchmark, get_recent_history, export_history_csv

app = Flask(__name__, static_folder="../frontend", static_url_path="/static")

DATASET = []
SEARCH_TARGET = -1
DATASET_SEED = 42
DATASET_LOCK = threading.Lock()

MAX_DATASET_SIZE = 2_000_000
MAX_WORKERS = min(os.cpu_count() or 1, 8)
DEFAULT_REPETITIONS = 3

initialize_db()  # Persistent SQLite history database


def error_response(message, status_code=400):
    return jsonify({"status": "error", "message": message}), status_code


def get_dataset_copy():
    with DATASET_LOCK:
        return DATASET.copy() if DATASET else None


def validate_workers(value):
    try:
        workers = int(value)
    except (TypeError, ValueError):
        raise ValueError("Workers must be a valid integer.")
    if workers < 1 or workers > MAX_WORKERS:
        raise ValueError(f"Workers must be between 1 and {MAX_WORKERS}.")
    return workers


def validate_repetitions(value):
    try:
        repetitions = int(value)
    except (TypeError, ValueError):
        raise ValueError("Repetitions must be an integer.")
    if repetitions < 1 or repetitions > 5:
        raise ValueError("Repetitions must be between 1 and 5.")
    return repetitions


class ResourceMonitor:
    """Samples this Flask process and its multiprocessing children."""
    def __init__(self, interval=0.10):
        self.interval = interval
        self.stop_event = threading.Event()
        self.thread = None
        self.peak_cpu_percent = 0.0
        self.peak_memory_mb = 0.0
        self.samples = 0
        self.process = psutil.Process(os.getpid())

    def _sample_loop(self):
        cpu_count = max(psutil.cpu_count(logical=True) or 1, 1)
        while not self.stop_event.is_set():
            try:
                processes = [self.process] + self.process.children(recursive=True)
                total_cpu = 0.0
                total_memory = 0
                for proc in processes:
                    try:
                        total_cpu += proc.cpu_percent(interval=None)
                        total_memory += proc.memory_info().rss
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                # Normalize to total machine capacity (0-100%).
                normalized_cpu = min(total_cpu / cpu_count, 100.0)
                self.peak_cpu_percent = max(self.peak_cpu_percent, normalized_cpu)
                self.peak_memory_mb = max(
                    self.peak_memory_mb, total_memory / (1024 * 1024)
                )
                self.samples += 1
            except (psutil.Error, OSError):
                pass
            self.stop_event.wait(self.interval)

    def start(self):
        try:
            self.process.cpu_percent(interval=None)
            self.thread = threading.Thread(target=self._sample_loop, daemon=True)
            self.thread.start()
        except psutil.Error:
            self.thread = None

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2)
        return {
            "peak_cpu_percent": round(self.peak_cpu_percent, 1),
            "peak_memory_mb": round(self.peak_memory_mb, 1),
            "samples": self.samples,
            "cpu_measurement": "Peak sampled CPU usage normalized to total logical CPU capacity",
            "memory_measurement": "Peak RSS of Flask process plus active child processes"
        }


def run_with_resource_monitor(function):
    monitor = ResourceMonitor()
    monitor.start()
    try:
        result = function()
    finally:
        resources = monitor.stop()
    result["resources"] = resources
    return result


@app.route("/")
def home():
    return send_from_directory("../frontend", "index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "success", "message": "ParallelLab backend is running"})


@app.route("/api/system-info", methods=["GET"])
def system_info():
    return jsonify({
        "platform": platform.system(),
        "processor": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or 1,
        "max_workers": MAX_WORKERS,
        "python_version": sys.version.split()[0],
        "total_memory_mb": round(psutil.virtual_memory().total / (1024 * 1024), 1)
    })


@app.route("/api/dataset", methods=["POST"])
def create_dataset():
    global DATASET, SEARCH_TARGET, DATASET_SEED
    body = request.get_json(silent=True) or {}
    try:
        size = int(body.get("size", 500000))
        seed = int(body.get("seed", 42))
        if size < 1 or size > MAX_DATASET_SIZE:
            return error_response(
                f"Dataset size must be between 1 and {MAX_DATASET_SIZE:,}."
            )
        if seed < 0 or seed > 4294967295:
            return error_response("Seed must be between 0 and 4294967295.")
        data, target = generate_dataset(size, seed)
        with DATASET_LOCK:
            DATASET = data
            SEARCH_TARGET = target
            DATASET_SEED = seed
        return jsonify({
            "status": "success",
            "message": "Dataset generated successfully.",
            "dataset_size": len(data),
            "target": target,
            "seed": seed,
            "target_occurrences": data.count(target),
            "preview": get_dataset_preview(data),
            "minimum": min(data),
            "maximum": max(data),
            "max_dataset_size": MAX_DATASET_SIZE
        })
    except (TypeError, ValueError) as error:
        return error_response(str(error))


@app.route("/api/sort", methods=["POST"])
def run_sorting():
    body = request.get_json(silent=True) or {}
    data = get_dataset_copy()
    if data is None:
        return error_response("Please generate a dataset before sorting.")
    try:
        workers = validate_workers(body.get("workers", 4))
        repetitions = validate_repetitions(body.get("repetitions", DEFAULT_REPETITIONS))
        result = run_with_resource_monitor(
            lambda: benchmark_sort(data, workers, repetitions)
        )
        with DATASET_LOCK:
            dataset_seed = DATASET_SEED
        result["seed"] = dataset_seed
        saved = save_benchmark("sorting", result, dataset_seed)
        result["history_id"] = saved["id"]
        result["created_at"] = saved["created_at"]
        result["status"] = "success"
        return jsonify(result)
    except (TypeError, ValueError) as error:
        return error_response(str(error))


@app.route("/api/search", methods=["POST"])
def run_searching():
    body = request.get_json(silent=True) or {}
    data = get_dataset_copy()
    if data is None:
        return error_response("Please generate a dataset before searching.")
    try:
        workers = validate_workers(body.get("workers", 4))
        repetitions = validate_repetitions(body.get("repetitions", DEFAULT_REPETITIONS))
        method = str(body.get("method", "linear")).lower()
        if method not in ("linear", "binary"):
            return error_response("Search method must be linear or binary.")
        target = int(body.get("target", SEARCH_TARGET))
        result = run_with_resource_monitor(
            lambda: benchmark_search(data, target, workers, method, repetitions)
        )
        with DATASET_LOCK:
            dataset_seed = DATASET_SEED
        result["seed"] = dataset_seed
        result["method"] = method
        saved = save_benchmark("searching", result, dataset_seed)
        result["history_id"] = saved["id"]
        result["created_at"] = saved["created_at"]
        result["status"] = "success"
        return jsonify(result)
    except (TypeError, ValueError) as error:
        return error_response(str(error))


@app.route("/api/history/<category>", methods=["GET"])
def benchmark_history(category):
    if category not in ("sorting", "searching"):
        return error_response("History category must be sorting or searching.")
    return jsonify({"status":"success","category":category,"limit":10,
                    "results":get_recent_history(category,limit=10)})

@app.route("/api/history/<category>/csv", methods=["GET"])
def download_history_csv(category):
    from flask import Response
    if category not in ("sorting", "searching"):
        return error_response("History category must be sorting or searching.")
    csv_bytes,count=export_history_csv(category)
    filename=f"parallellab_{category}_history.csv"
    return Response(csv_bytes,mimetype="text/csv; charset=utf-8",headers={
        "Content-Disposition":f'attachment; filename="{filename}"',
        "X-Exported-Records":str(count)})


if __name__ == "__main__":
    print("\n================================")
    print("         PARALLELLAB")
    print("================================")
    print("Starting Flask backend...")
    print(f"Logical CPU cores: {os.cpu_count()}")
    print(f"Maximum workers: {MAX_WORKERS}")
    print(f"Maximum dataset: {MAX_DATASET_SIZE:,}")
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
