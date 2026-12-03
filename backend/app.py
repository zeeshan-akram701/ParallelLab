
from flask import Flask, jsonify, request, send_from_directory

import os
import platform
import threading

from algorithms import (
    generate_dataset,
    get_dataset_preview,
    sequential_sort,
    parallel_sort,
    sequential_search,
    parallel_search
)


# ==================================
# FLASK APPLICATION
# ==================================

app = Flask(
    __name__,
    static_folder="../frontend",
    static_url_path="/static"
)


# ==================================
# GLOBAL DATASET STORAGE
# ==================================

DATASET = []
SEARCH_TARGET = -1

DATASET_LOCK = threading.Lock()

MAX_DATASET_SIZE = 1_000_000


# ==================================
# FRONTEND HOME PAGE
# ==================================

@app.route("/")
def home():

    return send_from_directory(
        app.static_folder,
        "index.html"
    )


# ==================================
# API 1: HEALTH CHECK
# ==================================

@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "status": "success",
        "message": "ParallelLab backend is running"
    })


# ==================================
# API 2: SYSTEM INFORMATION
# ==================================

@app.route("/api/system-info", methods=["GET"])
def system_info():

    return jsonify({
        "platform": platform.system(),
        "processor": platform.processor() or "Unknown",
        "cpu_cores": os.cpu_count() or 1,
        "python_version": platform.python_version()
    })


# ==================================
# API 3: GENERATE DATASET
# ==================================

@app.route("/api/dataset", methods=["POST"])
def create_dataset():

    global DATASET, SEARCH_TARGET

    try:

        body = request.get_json(silent=True) or {}

        size = int(body.get("size", 500_000))

        if not 1 <= size <= MAX_DATASET_SIZE:

            return jsonify({
                "status": "error",
                "message": "Dataset size must be between 1 and 1,000,000"
            }), 400

        seed = int(body.get("seed", 42))

        if not 0 <= seed <= 2**32 - 1:

            return jsonify({
                "status": "error",
                "message": "Seed must be between 0 and 4294967295"
            }), 400

        data, target = generate_dataset(size, seed)

        with DATASET_LOCK:

            DATASET = data
            SEARCH_TARGET = target

        return jsonify({
            "status": "success",
            "message": "Dataset generated successfully",
            "dataset_size": len(data),
            "target": target,
            "target_occurrences": data.count(target),
            "preview": get_dataset_preview(data),
            "minimum": min(data),
            "maximum": max(data)
        })

    except (TypeError, ValueError):

        return jsonify({
            "status": "error",
            "message": "Invalid dataset size or seed"
        }), 400



# ---------------- PERFORMANCE METRICS ----------------

def calculate_metrics(sequential_time, parallel_time, workers):

    speedup = (
        sequential_time / parallel_time
        if parallel_time > 0 else 0
    )

    efficiency = (
        speedup / workers * 100
        if workers > 0 else 0
    )

    return {
        "sequential_time_ms": round(sequential_time * 1000, 3),
        "parallel_time_ms": round(parallel_time * 1000, 3),
        "speedup": round(speedup, 3),
        "efficiency_percent": round(efficiency, 2)
    }


# ---------------- SORT API ----------------

@app.route("/api/sort", methods=["POST"])
def run_sort():

    try:
        body = request.get_json(silent=True) or {}

        workers = int(body.get("workers", 4))
        max_workers = min(os.cpu_count() or 1, 8)

        if not 1 <= workers <= max_workers:
            return jsonify({
                "status": "error",
                "message": f"Workers must be between 1 and {max_workers}"
            }), 400

        with DATASET_LOCK:
            data = DATASET

        if not data:
            return jsonify({
                "status": "error",
                "message": "Generate a dataset first"
            }), 400

        # Sequential sorting
        sequential_result, sequential_time = sequential_sort(data)

        # Actual multiprocessing sorting
        parallel_result, parallel_time = parallel_sort(data, workers)

        metrics = calculate_metrics(
            sequential_time,
            parallel_time,
            workers
        )

        return jsonify({
            "status": "success",
            "algorithm": "Parallel Sorting",
            "workers": workers,
            "dataset_size": len(data),
            "correct": sequential_result == parallel_result,
            "metrics": metrics,
            "preview_first_20": parallel_result[:20],
            "preview_last_20": parallel_result[-20:]
        })

    except (TypeError, ValueError):
        return jsonify({
            "status": "error",
            "message": "Invalid worker count"
        }), 400

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


# ---------------- SEARCH API ----------------

@app.route("/api/search", methods=["POST"])
def run_search():

    try:
        body = request.get_json(silent=True) or {}

        workers = int(body.get("workers", 4))
        max_workers = min(os.cpu_count() or 1, 8)

        if not 1 <= workers <= max_workers:
            return jsonify({
                "status": "error",
                "message": f"Workers must be between 1 and {max_workers}"
            }), 400

        with DATASET_LOCK:
            data = DATASET
            default_target = SEARCH_TARGET

        if not data:
            return jsonify({
                "status": "error",
                "message": "Generate a dataset first"
            }), 400

        target = int(body.get("target", default_target))

        # Sequential searching
        sequential_positions, sequential_time = sequential_search(
            data, target
        )

        # Actual multiprocessing searching
        parallel_positions, parallel_time = parallel_search(
            data, target, workers
        )

        metrics = calculate_metrics(
            sequential_time,
            parallel_time,
            workers
        )

        return jsonify({
            "status": "success",
            "algorithm": "Parallel Searching",
            "workers": workers,
            "dataset_size": len(data),
            "target": target,
            "occurrences": len(parallel_positions),
            "correct": sequential_positions == parallel_positions,
            "metrics": metrics,
            "first_20_positions": parallel_positions[:20]
        })

    except (TypeError, ValueError):
        return jsonify({
            "status": "error",
            "message": "Invalid worker count or search target"
        }), 400

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


# ==================================
# START SERVER
# ==================================

if __name__ == "__main__":
    print("\n================================")
    print("       PARALLELLAB SERVER")
    print("================================")
    print("Starting Flask backend...")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )
