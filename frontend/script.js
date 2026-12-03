
// ---------------- DOM ELEMENTS ----------------

const generateBtn = document.getElementById("generate-btn");
const sortBtn = document.getElementById("sort-btn");
const searchBtn = document.getElementById("search-btn");

const message = document.getElementById("message");

let datasetGenerated = false;
let performanceChart = null;


// ---------------- HELPER FUNCTIONS ----------------

function formatNumber(number) {
    return Number(number).toLocaleString();
}

function showMessage(text, type = "") {
    message.textContent = text;
    message.className = "message " + type;
}

function setLoading(button, loading, originalText) {
    button.disabled = loading;
    button.textContent = loading ? "Processing..." : originalText;
}

async function apiRequest(url, body = null) {

    const options = {
        method: body ? "POST" : "GET",
        headers: {}
    };

    if (body) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }

    const response = await fetch(url, options);

    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.message || "Request failed");
    }

    return result;
}


// ---------------- SYSTEM INFORMATION ----------------

async function loadSystemInfo() {

    try {
        const result = await apiRequest("/api/system-info");

        document.getElementById("cpu-cores").textContent =
            result.cpu_cores;

        document.getElementById("system-name").textContent =
            result.platform + " | " + result.python_version;

        document.getElementById("server-status").textContent =
            "Connected";

    } catch (error) {
        document.getElementById("server-status").textContent =
            "Disconnected";

        document.getElementById("system-name").textContent =
            "Server unavailable";
    }
}


// ---------------- BACKEND HEALTH CHECK ----------------

async function checkServer() {

    try {
        await apiRequest("/api/health");

        document.getElementById("server-status").textContent =
            "Connected";

    } catch (error) {
        document.getElementById("server-status").textContent =
            "Disconnected";
    }
}


// ---------------- GENERATE DATASET ----------------

generateBtn.addEventListener("click", async () => {

    const size = Number(
        document.getElementById("dataset-size").value
    );

    const seed = Number(
        document.getElementById("seed").value
    );

    if (!Number.isInteger(seed) || seed < 0 || seed > 4294967295) {
        showMessage("Please enter a valid random seed.", "error");
        return;
    }

    setLoading(generateBtn, true, "Generate Dataset →");

    try {

        const result = await apiRequest("/api/dataset", {
            size: size,
            seed: seed
        });

        datasetGenerated = true;

        document.getElementById("dataset-count").textContent =
            formatNumber(result.dataset_size);

        document.getElementById("target-value").textContent =
            result.target;

        document.getElementById("minimum-value").textContent =
            formatNumber(result.minimum);

        document.getElementById("maximum-value").textContent =
            formatNumber(result.maximum);

        document.getElementById("target-occurrences").textContent =
            formatNumber(result.target_occurrences);

        document.getElementById("search-target").value =
            result.target;

        document.getElementById("dataset-preview").textContent =
            result.preview.map(formatNumber).join(", ");

        document.getElementById("correctness").textContent = "--";

        document.getElementById("active-workers").textContent = "0";

        sortBtn.disabled = false;
        searchBtn.disabled = false;

        resetPerformance();

        document.getElementById("sort-result").textContent =
            "No sorting performed yet.";

        document.getElementById("search-result").textContent =
            "No searching performed yet.";

        showMessage(
            "Dataset generated successfully. You can now run sorting and searching.",
            "success"
        );

    } catch (error) {
        showMessage(error.message, "error");

    } finally {
        setLoading(generateBtn, false, "Generate Dataset →");
    }
});


// ---------------- PERFORMANCE CHART ----------------

function updateChart(sequentialTime, parallelTime) {

    const canvas = document.getElementById("performance-chart");

    if (performanceChart) {
        performanceChart.destroy();
    }

    performanceChart = new Chart(canvas, {
        type: "bar",

        data: {
            labels: ["Sequential", "Parallel"],

            datasets: [{
                label: "Execution Time (ms)",
                data: [sequentialTime, parallelTime],
                backgroundColor: [
                    "#9b8cff",
                    "#60a5fa"
                ],
                borderRadius: 7,
                maxBarThickness: 90
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: false
                }
            },

            scales: {
                x: {
                    ticks: {
                        color: "#aab7cc"
                    },
                    grid: {
                        display: false
                    }
                },

                y: {
                    beginAtZero: true,
                    ticks: {
                        color: "#aab7cc"
                    },
                    grid: {
                        color: "#293650"
                    },
                    title: {
                        display: true,
                        text: "Milliseconds",
                        color: "#aab7cc"
                    }
                }
            }
        }
    });
}


// ---------------- UPDATE METRICS ----------------

function displayMetrics(metrics, workers, correct) {

    document.getElementById("sequential-time").textContent =
        metrics.sequential_time_ms;

    document.getElementById("parallel-time").textContent =
        metrics.parallel_time_ms;

    document.getElementById("speedup").textContent =
        metrics.speedup + "x";

    document.getElementById("efficiency").textContent =
        metrics.efficiency_percent + "%";

    document.getElementById("active-workers").textContent =
        workers;

    document.getElementById("correctness").textContent =
        correct ? "Passed" : "Failed";

    updateChart(
        metrics.sequential_time_ms,
        metrics.parallel_time_ms
    );
}


function resetPerformance() {

    document.getElementById("sequential-time").textContent = "--";
    document.getElementById("parallel-time").textContent = "--";
    document.getElementById("speedup").textContent = "--";
    document.getElementById("efficiency").textContent = "--";

    if (performanceChart) {
        performanceChart.destroy();
        performanceChart = null;
    }
}


// ---------------- RUN SORTING ----------------

sortBtn.addEventListener("click", async () => {

    const workers = Number(
        document.getElementById("workers").value
    );

    setLoading(sortBtn, true, "↕ Run Sorting");

    try {

        const result = await apiRequest("/api/sort", {
            workers: workers
        });

        displayMetrics(
            result.metrics,
            result.workers,
            result.correct
        );

        document.getElementById("sort-result").textContent =
            result.preview_first_20.map(formatNumber).join(", ");

        const correctnessMessage = result.correct
            ? "Sorting completed successfully. Output verified."
            : "Warning: Sorting output verification failed.";

        showMessage(
            correctnessMessage +
            " Sequential: " + result.metrics.sequential_time_ms +
            " ms | Parallel: " + result.metrics.parallel_time_ms +
            " ms",
            result.correct ? "success" : "error"
        );

    } catch (error) {
        showMessage(error.message, "error");

    } finally {
        setLoading(sortBtn, false, "↕ Run Sorting");
    }
});


// ---------------- RUN SEARCHING ----------------

searchBtn.addEventListener("click", async () => {

    const workers = Number(
        document.getElementById("workers").value
    );

    const target = Number(
        document.getElementById("search-target").value
    );

    if (!Number.isInteger(target)) {
        showMessage("Please enter a valid integer search target.", "error");
        return;
    }

    setLoading(searchBtn, true, "⌕ Run Searching");

    try {

        const result = await apiRequest("/api/search", {
            workers: workers,
            target: target
        });

        displayMetrics(
            result.metrics,
            result.workers,
            result.correct
        );

        document.getElementById("search-result").textContent =
            "Target: " + result.target +
            "\nOccurrences: " + result.occurrences +
            "\nFirst matching positions: " +
            result.first_20_positions.join(", ");

        const correctnessMessage = result.correct
            ? "Searching completed successfully. Results verified."
            : "Warning: Searching result verification failed.";

        showMessage(
            correctnessMessage +
            " Sequential: " + result.metrics.sequential_time_ms +
            " ms | Parallel: " + result.metrics.parallel_time_ms +
            " ms",
            result.correct ? "success" : "error"
        );

    } catch (error) {
        showMessage(error.message, "error");

    } finally {
        setLoading(searchBtn, false, "⌕ Run Searching");
    }
});


// ---------------- INITIALIZE DASHBOARD ----------------

loadSystemInfo();
checkServer();
