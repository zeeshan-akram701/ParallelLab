
// =====================================================
// PARALLELLAB - FRONTEND JAVASCRIPT
// =====================================================
// ---------------- DOM ELEMENTS ----------------

const generateBtn = document.getElementById("generate-btn");
const sortBtn = document.getElementById("sort-btn");
const searchBtn = document.getElementById("search-btn");

const message = document.getElementById("message");

const datasetSize = document.getElementById("dataset-size");
const seedInput = document.getElementById("seed");

const workersSelect = document.getElementById("workers");
const repetitionsSelect = document.getElementById("repetitions");

const searchMethod = document.getElementById("search-method");
const searchTarget = document.getElementById("search-target");

let datasetGenerated = false;
let performanceChart = null;
let workerChart = null;
let overheadChart = null;
let latestBenchmark = null;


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


function setExecutionButtonsDisabled(disabled) {
    sortBtn.disabled = disabled || !datasetGenerated;
    searchBtn.disabled = disabled || !datasetGenerated;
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

        // Restrict workers according to available CPU cores.
        const maxWorkers = Math.min(
            result.max_workers || result.cpu_cores,
            8
        );

        Array.from(workersSelect.options).forEach(option => {

            option.disabled = Number(option.value) > maxWorkers;

        });

        if (Number(workersSelect.value) > maxWorkers) {
            workersSelect.value = String(maxWorkers);
        }

    } catch (error) {

        document.getElementById("server-status").textContent =
            "Disconnected";

        document.getElementById("system-name").textContent =
            "Server unavailable";

        showMessage(
            "Unable to connect to the backend. Please start Flask.",
            "error"
        );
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


// ---------------- RESET RESULTS ----------------

function resetResults() {

    document.getElementById("correctness").textContent = "--";

    document.getElementById("active-workers").textContent = "0";

    document.getElementById("sort-result").textContent =
        "No sorting performed yet.";

    document.getElementById("search-result").textContent =
        "No searching performed yet.";

    document.getElementById("sort-extra").textContent = "";

    document.getElementById("benchmark-algorithm").textContent = "--";

    document.getElementById("benchmark-size").textContent = "--";

    document.getElementById("benchmark-workers").textContent = "--";

    document.getElementById("benchmark-runs").textContent = "--";

    resetPerformance();
    resetOptimization();
}


// ---------------- GENERATE DATASET ----------------

generateBtn.addEventListener("click", async () => {

    const size = Number(datasetSize.value);

    const seed = Number(seedInput.value);

    if (!Number.isInteger(seed) || seed < 0 || seed > 4294967295) {

        showMessage(
            "Please enter a valid random seed.",
            "error"
        );

        return;
    }

    if (!Number.isInteger(size) || size < 1 || size > 2000000) {

        showMessage(
            "Dataset size must be between 1 and 2,000,000.",
            "error"
        );

        return;
    }

    generateBtn.disabled = true;
    sortBtn.disabled = true;
    searchBtn.disabled = true;

    setLoading(
        generateBtn,
        true,
        "Generate Dataset →"
    );

    showMessage(
        "Generating dataset. Please wait...",
        ""
    );

    try {

        const result = await apiRequest("/api/dataset", {

            size: size,
            seed: seed

        });

        datasetGenerated = true;

        // Dataset overview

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

        // Automatically use the generated search target.

        searchTarget.value = result.target;

        // Dataset preview

        document.getElementById("dataset-preview").textContent =
            result.preview.map(formatNumber).join(", ");

        // Reset previous experiment results.

        resetResults();

        setExecutionButtonsDisabled(false);

        showMessage(
            "Dataset generated successfully: " +
            formatNumber(result.dataset_size) +
            " elements are ready for experiments.",
            "success"
        );

    } catch (error) {

        datasetGenerated = false;

        setExecutionButtonsDisabled(true);

        showMessage(error.message, "error");

    } finally {

        setLoading(
            generateBtn,
            false,
            "Generate Dataset →"
        );
    }
});


// ---------------- PERFORMANCE CHART ----------------

function updateChart(sequentialTime, parallelTime) {

    const canvas = document.getElementById("performance-chart");

    if (!canvas || typeof Chart === "undefined") return;

    if (performanceChart) {
        performanceChart.destroy();
    }

    performanceChart = new Chart(canvas, {

        type: "bar",

        data: {

            labels: [
                "Sequential",
                "Parallel"
            ],

            datasets: [{

                label: "Execution Time (ms)",

                data: [
                    sequentialTime,
                    parallelTime
                ],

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
                },

                tooltip: {

                    callbacks: {

                        label: function(context) {

                            return context.raw.toFixed(3) + " ms";

                        }
                    }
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


// ---------------- UPDATE PERFORMANCE METRICS ----------------

function displayMetrics(metrics, result) {

    document.getElementById("sequential-time").textContent =
        metrics.sequential_time_ms.toFixed(3) + " ms";

    document.getElementById("parallel-time").textContent =
        metrics.parallel_time_ms.toFixed(3) + " ms";

    document.getElementById("speedup").textContent =
        metrics.speedup.toFixed(3) + "x";

    document.getElementById("efficiency").textContent =
        metrics.efficiency_percent.toFixed(2) + "%";

    document.getElementById("active-workers").textContent =
        result.workers;

    document.getElementById("correctness").textContent =
        result.correct ? "Passed" : "Failed";

    // Benchmark information

    document.getElementById("benchmark-size").textContent =
        formatNumber(result.dataset_size);

    document.getElementById("benchmark-workers").textContent =
        result.workers;

    document.getElementById("benchmark-runs").textContent =
        result.repetitions;

    document.getElementById("benchmark-algorithm").textContent =
        result.algorithm;

    // Performance chart

    updateChart(
        metrics.sequential_time_ms,
        metrics.parallel_time_ms
    );

    updateOptimization(result);
}


// ---------------- RESET PERFORMANCE ----------------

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


// ---------------- RUN MERGE SORT ----------------

sortBtn.addEventListener("click", async () => {

    const workers = Number(workersSelect.value);

    const repetitions = Number(repetitionsSelect.value);

    setLoading(
        sortBtn,
        true,
        "↕ Run Merge Sort"
    );

    searchBtn.disabled = true;
    generateBtn.disabled = true;

    showMessage(
        "Running sequential and parallel Merge Sort benchmarks. Please wait...",
        ""
    );

    try {

        const result = await apiRequest("/api/sort", {

            workers: workers,

            repetitions: repetitions

        });

        // Update metrics

        displayMetrics(
            result.metrics,
            result
        );
        refreshBenchmarkHistory();

        // Display sorting output

        document.getElementById("sort-result").textContent =
            result.sorted_preview.map(formatNumber).join(", ");

        document.getElementById("sort-extra").textContent =
            "Last 20 sorted elements: " +
            result.sorted_end_preview.map(formatNumber).join(", ");

        // Verification message

        const correctnessMessage = result.correct

            ? "Merge Sort completed successfully. Sequential and parallel outputs match."

            : "Warning: Sorting verification failed.";

        showMessage(

            correctnessMessage +

            " Sequential: " +
            result.metrics.sequential_time_ms +
            " ms | Parallel: " +
            result.metrics.parallel_time_ms +
            " ms",

            result.correct ? "success" : "error"
        );

    } catch (error) {

        showMessage(error.message, "error");

    } finally {

        setLoading(
            sortBtn,
            false,
            "↕ Run Merge Sort"
        );

        generateBtn.disabled = false;

        searchBtn.disabled = !datasetGenerated;
    }
});


// ---------------- RUN SEARCHING ----------------

searchBtn.addEventListener("click", async () => {

    const workers = Number(workersSelect.value);

    const repetitions = Number(repetitionsSelect.value);

    const target = Number(searchTarget.value);

    const method = searchMethod.value;

    if (!Number.isInteger(target)) {

        showMessage(
            "Please enter a valid integer search target.",
            "error"
        );

        return;
    }

    const buttonText = "⌕ Run Search";

    setLoading(
        searchBtn,
        true,
        buttonText
    );

    sortBtn.disabled = true;
    generateBtn.disabled = true;

    showMessage(

        "Running sequential and parallel " +
        method +
        " search benchmarks. Please wait...",

        ""
    );

    try {

        const result = await apiRequest("/api/search", {

            workers: workers,

            target: target,

            method: method,

            repetitions: repetitions

        });

        // Update performance metrics

        displayMetrics(
            result.metrics,
            result
        );
        refreshBenchmarkHistory();

        // Display searching results

        document.getElementById("search-result").textContent =

            "Algorithm: " + result.algorithm +

            "\nTarget: " + result.target +

            "\nOccurrences: " + formatNumber(result.occurrences) +

            "\nFirst matching positions: " +

            result.positions_preview.map(formatNumber).join(", ") +

            (result.preprocessing_note
                ? "\nNote: " + result.preprocessing_note
                : "");

        // Verification message

        const correctnessMessage = result.correct

            ? result.algorithm +
              " completed successfully. Sequential and parallel results match."

            : "Warning: Searching verification failed.";

        showMessage(

            correctnessMessage +

            " Sequential: " +
            result.metrics.sequential_time_ms +
            " ms | Parallel: " +
            result.metrics.parallel_time_ms +
            " ms",

            result.correct ? "success" : "error"
        );

    } catch (error) {

        showMessage(error.message, "error");

    } finally {

        setLoading(
            searchBtn,
            false,
            buttonText
        );

        generateBtn.disabled = false;

        sortBtn.disabled = !datasetGenerated;
    }
});



// ---------------- OPTIMIZATION ANALYSIS ----------------

function updateOptimization(result) {
    const metrics = result.metrics || {};
    const resources = result.resources || {};
    const workerStats = result.worker_stats || [];

    latestBenchmark = result;

    document.getElementById("load-balance").textContent =
        Number(metrics.load_balance_percent || 0).toFixed(2) + "%";
    document.getElementById("coordination-overhead").textContent =
        Number(metrics.coordination_overhead_ms || 0).toFixed(3) + " ms";
    document.getElementById("cpu-utilization").textContent =
        Number(resources.peak_cpu_percent || 0).toFixed(1) + "%";
    document.getElementById("memory-usage").textContent =
        Number(resources.peak_memory_mb || 0).toFixed(1) + " MB";
    document.getElementById("merge-time").textContent =
        Number(metrics.merge_time_ms || 0).toFixed(3) + " ms";
    document.getElementById("optimization-worker-count").textContent =
        result.workers ?? "--";

    const tableBody = document.getElementById("worker-table-body");
    tableBody.replaceChildren();

    if (workerStats.length === 0) {
        tableBody.innerHTML =
            '<tr><td colspan="4" class="empty-table">No worker-level measurements for this run.</td></tr>';
    } else {
        workerStats.forEach(worker => {
            const row = document.createElement("tr");
            [
                "Worker " + worker.worker,
                formatNumber(worker.start_index),
                formatNumber(worker.elements),
                Number(worker.compute_time_ms).toFixed(3) + " ms"
            ].forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });
            tableBody.appendChild(row);
        });
    }

    document.getElementById("worker-table-note").textContent =
        workerStats.length + " workers measured in the latest repetition";

    updateWorkerChart(workerStats);
    updateOverheadChart(metrics, workerStats);

    const exportButton = document.getElementById("export-csv-btn");
    if (exportButton) exportButton.disabled = false;
    document.getElementById("export-status").textContent =
        "Latest benchmark is ready to export.";
}


function updateWorkerChart(workerStats) {
    const canvas = document.getElementById("worker-chart");
    if (!canvas || typeof Chart === "undefined") return;
    if (workerChart) workerChart.destroy();

    workerChart = new Chart(canvas, {
        type: "bar",
        data: {
            labels: workerStats.map(item => "Worker " + item.worker),
            datasets: [{
                label: "Worker computation (ms)",
                data: workerStats.map(item => item.compute_time_ms),
                backgroundColor: "#60a5fa",
                borderRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: "#aab7cc" }, grid: { display: false } },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#aab7cc" },
                    grid: { color: "#293650" }
                }
            }
        }
    });
}


function updateOverheadChart(metrics, workerStats) {
    const canvas = document.getElementById("overhead-chart");
    if (!canvas || typeof Chart === "undefined") return;
    if (overheadChart) overheadChart.destroy();

    const slowestWorker = workerStats.length
        ? Math.max(...workerStats.map(item => Number(item.compute_time_ms)))
        : 0;
    const coordination = Math.max(0, Number(metrics.coordination_overhead_ms || 0));
    const merge = Math.max(0, Number(metrics.merge_time_ms || 0));

    overheadChart = new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: ["Slowest worker computation", "Estimated coordination", "Final merge"],
            datasets: [{
                data: [slowestWorker, coordination, merge],
                backgroundColor: ["#60a5fa", "#f59e0b", "#9b8cff"],
                borderColor: "#0d1629",
                borderWidth: 3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { color: "#aab7cc", padding: 14 }
                }
            }
        }
    });
}


function resetOptimization() {
    latestBenchmark = null;
    ["load-balance", "coordination-overhead", "cpu-utilization",
     "memory-usage", "merge-time", "optimization-worker-count"].forEach(id => {
        const element = document.getElementById(id);
        if (element) element.textContent = "--";
    });

    const body = document.getElementById("worker-table-body");
    if (body) {
        body.innerHTML =
            '<tr><td colspan="4" class="empty-table">No worker measurements available yet.</td></tr>';
    }
    const exportButton = document.getElementById("export-csv-btn");
    if (exportButton) exportButton.disabled = true;
    const status = document.getElementById("export-status");
    if (status) status.textContent = "Run sorting or searching to enable export.";

    if (workerChart) { workerChart.destroy(); workerChart = null; }
    if (overheadChart) { overheadChart.destroy(); overheadChart = null; }
}


function exportBenchmarkCSV() {
    if (!latestBenchmark) return;

    const result = latestBenchmark;
    const metrics = result.metrics || {};
    const resources = result.resources || {};
    const rows = [
        ["ParallelLab Benchmark Report"],
        ["Algorithm", result.algorithm],
        ["Dataset Size", result.dataset_size],
        ["Workers", result.workers],
        ["Repetitions", result.repetitions],
        ["Correctness", result.correct],
        [],
        ["Metric", "Value"],
        ["Sequential Time (ms)", metrics.sequential_time_ms],
        ["Parallel Time (ms)", metrics.parallel_time_ms],
        ["Speedup", metrics.speedup],
        ["Parallel Efficiency (%)", metrics.efficiency_percent],
        ["Load Balance (%)", metrics.load_balance_percent],
        ["Estimated Coordination Overhead (ms)", metrics.coordination_overhead_ms],
        ["Final Merge Time (ms)", metrics.merge_time_ms],
        ["Peak CPU Utilization (%)", resources.peak_cpu_percent],
        ["Peak Memory (MB)", resources.peak_memory_mb],
        [],
        ["Worker", "Start Index", "Elements Assigned", "Compute Time (ms)"]
    ];

    (result.worker_stats || []).forEach(worker => {
        rows.push([
            "Worker " + worker.worker,
            worker.start_index,
            worker.elements,
            worker.compute_time_ms
        ]);
    });

    const csv = rows.map(row => row.map(value => {
        const text = value === undefined || value === null ? "" : String(value);
        return '"' + text.replace(/"/g, '""') + '"';
    }).join(",")).join("\r\n");

    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "parallellab-benchmark.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);

    document.getElementById("export-status").textContent =
        "CSV export started.";
}

const exportButton = document.getElementById("export-csv-btn");
if (exportButton) {
    exportButton.addEventListener("click", exportBenchmarkCSV);
}


// ---------------- PERSISTENT BENCHMARK HISTORY ----------------
function historyNumber(value,digits=2){
    if(value===null||value===undefined||value==="") return "--";
    const n=Number(value); return Number.isFinite(n)?n.toFixed(digits):"--";
}
function historyDate(value){if(!value)return "--";const d=new Date(value);return Number.isNaN(d.getTime())?value:d.toLocaleString();}
function appendHistoryRow(tbody,values,correct){
    const row=document.createElement("tr");
    values.forEach(value=>{const cell=document.createElement("td");cell.textContent=value===null||value===undefined?"--":String(value);row.appendChild(cell);});
    const status=document.createElement("td");status.textContent=correct?"Passed":"Failed";status.className=correct?"history-pass":"history-fail";row.appendChild(status);tbody.appendChild(row);
}
function renderSortingHistory(records){
    const body=document.getElementById("sorting-history-body");body.replaceChildren();
    if(!records.length){body.innerHTML='<tr><td colspan="15" class="empty-table">No saved sorting experiments yet. Run Merge Sort to create your first record.</td></tr>';}
    else records.forEach(r=>appendHistoryRow(body,[historyDate(r.created_at),Number(r.dataset_size).toLocaleString(),r.seed,r.workers,r.repetitions,
      historyNumber(r.sequential_time_ms,3),historyNumber(r.parallel_time_ms,3),historyNumber(r.speedup,3)+"x",historyNumber(r.efficiency_percent)+"%",
      historyNumber(r.load_balance_percent)+"%",historyNumber(r.coordination_overhead_ms,3),historyNumber(r.merge_time_ms,3),
      historyNumber(r.cpu_utilization_percent)+"%",historyNumber(r.memory_usage_mb,1)],Boolean(r.correct)));
    document.getElementById("sorting-history-note").textContent=`Showing ${records.length} most recent saved sorting run(s).`;
}
function renderSearchingHistory(records){
    const body=document.getElementById("searching-history-body");body.replaceChildren();
    if(!records.length){body.innerHTML='<tr><td colspan="17" class="empty-table">No saved searching experiments yet. Run Linear or Binary Search to create your first record.</td></tr>';}
    else records.forEach(r=>appendHistoryRow(body,[historyDate(r.created_at),r.algorithm,Number(r.dataset_size).toLocaleString(),r.seed,r.workers,r.repetitions,r.target,
      Number(r.occurrences||0).toLocaleString(),historyNumber(r.sequential_time_ms,3),historyNumber(r.parallel_time_ms,3),historyNumber(r.speedup,3)+"x",
      historyNumber(r.efficiency_percent)+"%",historyNumber(r.load_balance_percent)+"%",historyNumber(r.coordination_overhead_ms,3),
      historyNumber(r.cpu_utilization_percent)+"%",historyNumber(r.memory_usage_mb,1)],Boolean(r.correct)));
    document.getElementById("searching-history-note").textContent=`Showing ${records.length} most recent saved searching run(s).`;
}
async function refreshBenchmarkHistory(){
    try{const [sorting,searching]=await Promise.all([apiRequest("/api/history/sorting"),apiRequest("/api/history/searching")]);
      renderSortingHistory(sorting.results||[]);renderSearchingHistory(searching.results||[]);
    }catch(error){document.getElementById("sorting-history-note").textContent="Could not load sorting history: "+error.message;
      document.getElementById("searching-history-note").textContent="Could not load searching history: "+error.message;}
}
document.getElementById("export-sorting-history").addEventListener("click",()=>{window.location.href="/api/history/sorting/csv";});
document.getElementById("export-searching-history").addEventListener("click",()=>{window.location.href="/api/history/searching/csv";});

// ---------------- NAVIGATION ACTIVE STATE ----------------

const navigationLinks = document.querySelectorAll(".nav-link");

navigationLinks.forEach(link => {

    link.addEventListener("click", () => {

        navigationLinks.forEach(item => {
            item.classList.remove("active");
        });

        link.classList.add("active");

    });
});


// ---------------- INITIALIZE DASHBOARD ----------------

loadSystemInfo();

checkServer();

refreshBenchmarkHistory();
