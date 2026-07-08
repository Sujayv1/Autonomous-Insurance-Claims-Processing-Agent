document.addEventListener("DOMContentLoaded", () => {
    // --- UI Elements ---
    const body = document.body;
    const themeToggleBtn = document.getElementById("theme-toggle-btn");
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const fileSelectBtn = document.getElementById("file-select-btn");
    const sampleBtns = document.querySelectorAll(".sample-btn");
    const loadingOverlay = document.getElementById("loading-overlay");
    const loadingText = document.getElementById("loading-text");
    const dashboardSection = document.getElementById("dashboard-section");
    
    // Output Elements
    const rawDocumentText = document.getElementById("raw-document-text");
    const extractedForm = document.getElementById("extracted-fields-form");
    const routeBadge = document.getElementById("route-badge");
    const routeReasoning = document.getElementById("route-reasoning");
    const clearBtn = document.getElementById("clear-btn");
    const saveFieldsBtn = document.getElementById("save-fields-btn");
    
    // Alerts
    const missingFieldsAlert = document.getElementById("missing-fields-alert");
    const missingFieldsList = document.getElementById("missing-fields-list");
    const consistencyContainer = document.getElementById("consistency-alerts-container");
    const allPassAlert = document.getElementById("all-pass-alert");
    
    // Metrics
    const metricMode = document.getElementById("metric-mode");
    const metricLatency = document.getElementById("metric-latency");
    const metricConfidence = document.getElementById("metric-confidence");
    const confidenceBar = document.getElementById("confidence-bar");
    const metricTimestamp = document.getElementById("metric-timestamp");
    
    // JSON Viewer elements
    const viewJsonBtn = document.getElementById("view-json-btn");
    const jsonModal = document.getElementById("json-modal");
    const jsonModalContent = document.getElementById("json-modal-content");
    const closeJsonModalBtn = document.getElementById("close-json-modal-btn");
    const closeJsonBtnFooter = document.getElementById("close-json-btn-footer");
    const copyJsonBtn = document.getElementById("copy-json-btn");

    let currentDocumentText = "";
    let latestJsonResponse = null;

    // --- 1. Theme Management (Light/Dark Mode) ---
    const savedTheme = localStorage.getItem("theme");
    if (savedTheme === "dark") {
        body.classList.remove("light-mode");
        body.classList.add("dark-mode");
        themeToggleBtn.innerHTML = '<i class="fa-solid fa-sun"></i>';
    } else {
        body.classList.add("light-mode");
        body.classList.remove("dark-mode");
        themeToggleBtn.innerHTML = '<i class="fa-solid fa-moon"></i>';
    }

    themeToggleBtn.addEventListener("click", () => {
        if (body.classList.contains("light-mode")) {
            body.classList.remove("light-mode");
            body.classList.add("dark-mode");
            themeToggleBtn.innerHTML = '<i class="fa-solid fa-sun"></i>';
            localStorage.setItem("theme", "dark");
        } else {
            body.classList.remove("dark-mode");
            body.classList.add("light-mode");
            themeToggleBtn.innerHTML = '<i class="fa-solid fa-moon"></i>';
            localStorage.setItem("theme", "light");
        }
    });

    // --- 2. File Selection & Drag-and-Drop ---
    fileSelectBtn.addEventListener("click", () => fileInput.click());
    
    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleUpload(e.target.files[0]);
        }
    });

    dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("dragover");
    });

    dropZone.addEventListener("dragleave", () => {
        dropZone.classList.remove("dragover");
    });

    dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer.files.length > 0) {
            handleUpload(e.dataTransfer.files[0]);
        }
    });

    // --- 3. Loading Samples ---
    sampleBtns.forEach(btn => {
        btn.addEventListener("click", async () => {
            const sampleName = btn.getAttribute("data-sample");
            
            let sampleText = "";
            const apiPromise = (async () => {
                const sampleResponse = await fetch(`/api/samples/${sampleName}`);
                if (!sampleResponse.ok) throw new Error("Failed to load sample claim");
                const sampleData = await sampleResponse.json();
                sampleText = sampleData.text;

                const processResponse = await fetch("/api/process-claim-text", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: sampleText })
                });

                if (!processResponse.ok) {
                    const errData = await processResponse.json();
                    throw new Error(errData.detail || "Failed to process claim text");
                }

                return await processResponse.json();
            })();

            try {
                const result = await runPipelineWorkflow(apiPromise);
                currentDocumentText = sampleText;
                renderResult(result);
            } catch (err) {
                showError("Processing failed: " + err.message);
            }
        });
    });

    // --- 4. Processing API Requests & Workflow Pipeline ---
    async function runPipelineWorkflow(apiCallPromise) {
        const stepUpload = document.getElementById("step-upload");
        const stepExtract = document.getElementById("step-extract");
        const stepAnalyze = document.getElementById("step-analyze");

        function setStepState(stepElement, state) {
            stepElement.className = `pipeline-step ${state}`;
            const statusIcon = stepElement.querySelector(".step-status");
            if (!statusIcon) return;
            
            if (state === "pending") {
                statusIcon.innerHTML = "";
            } else if (state === "active") {
                statusIcon.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i>';
            } else if (state === "complete") {
                statusIcon.innerHTML = '<i class="fa-solid fa-circle-check text-success"></i>';
            }
        }

        setStepState(stepUpload, "pending");
        setStepState(stepExtract, "pending");
        setStepState(stepAnalyze, "pending");

        loadingOverlay.classList.remove("hidden");

        try {
            // Stage 1: Upload & Parse
            setStepState(stepUpload, "active");
            await new Promise(resolve => setTimeout(resolve, 800));
            setStepState(stepUpload, "complete");

            // Stage 2: AI Field Extraction (Gemini)
            setStepState(stepExtract, "active");
            const result = await apiCallPromise;
            setStepState(stepExtract, "complete");

            // Stage 3: Audit & Route
            setStepState(stepAnalyze, "active");
            await new Promise(resolve => setTimeout(resolve, 800));
            setStepState(stepAnalyze, "complete");

            await new Promise(resolve => setTimeout(resolve, 400));
            return result;
        } catch (err) {
            setStepState(stepUpload, "pending");
            setStepState(stepExtract, "pending");
            setStepState(stepAnalyze, "pending");
            throw err;
        } finally {
            loadingOverlay.classList.add("hidden");
        }
    }

    async function handleUpload(file) {
        const formData = new FormData();
        formData.append("file", file);

        const apiPromise = (async () => {
            const response = await fetch("/api/process-claim", {
                method: "POST",
                body: formData
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || "Failed to process claim document");
            }
            return await response.json();
        })();

        try {
            const result = await runPipelineWorkflow(apiPromise);
            currentDocumentText = result.raw_text || "";
            renderResult(result);
        } catch (err) {
            showError("Processing failed: " + err.message);
        }
    }

    // --- 5. UI Render Helpers ---
    function showLoading(msg) {
        loadingText.textContent = msg;
        loadingOverlay.classList.remove("hidden");
    }

    function hideLoading() {
        loadingOverlay.classList.add("hidden");
    }

    function showError(msg) {
        alert(msg); // fallback alert for simplicity & standard platform feature (ponytail: stdlib)
    }

    function renderResult(result) {
        // Store latest JSON response
        latestJsonResponse = result;
        
        // Display sections
        dashboardSection.classList.remove("hidden");
        
        // Render raw document text
        rawDocumentText.textContent = currentDocumentText || "Raw text not available.";

        // Populate Form Fields
        const fields = result.extractedFields;
        for (const [key, value] of Object.entries(fields)) {
            const input = document.getElementById(key);
            if (input) {
                input.value = value !== null ? value : "";
            }
        }

        // Render Routing Badge
        updateRouteBadge(result.recommendedRoute, result.reasoning);

        // Render Missing Fields Alerts
        const missing = result.missingFields || [];
        if (missing.length > 0) {
            missingFieldsAlert.classList.remove("hidden");
            missingFieldsList.innerHTML = "";
            missing.forEach(field => {
                const li = document.createElement("li");
                li.textContent = field.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
                missingFieldsList.appendChild(li);
            });
        } else {
            missingFieldsAlert.classList.add("hidden");
        }

        // Render Consistency Alerts
        const warnings = result.consistencyWarnings || [];
        consistencyContainer.innerHTML = "";
        if (warnings.length > 0) {
            warnings.forEach(warn => {
                const div = document.createElement("div");
                div.className = "alert alert-danger";
                div.innerHTML = `
                    <div class="alert-title">
                        <i class="fa-solid fa-triangle-exclamation"></i>
                        <span>Consistency Alert</span>
                    </div>
                    <div>${warn}</div>
                `;
                consistencyContainer.appendChild(div);
            });
        }

        // Toggle overall success pass banner
        if (missing.length === 0 && warnings.length === 0) {
            allPassAlert.classList.remove("hidden");
        } else {
            allPassAlert.classList.add("hidden");
        }

        // Populate Metrics
        const meta = result.metadata || {};
        metricMode.textContent = meta.extraction_mode || "-";
        metricLatency.textContent = meta.processing_time_seconds ? `${meta.processing_time_seconds}s` : "-";
        
        const score = meta.confidence_score !== undefined ? meta.confidence_score : 0;
        metricConfidence.textContent = `${Math.round(score * 100)}%`;
        confidenceBar.style.width = `${score * 100}%`;
        
        if (score >= 0.90) {
            confidenceBar.style.backgroundColor = "var(--color-success)";
        } else if (score >= 0.70) {
            confidenceBar.style.backgroundColor = "var(--color-warning)";
        } else {
            confidenceBar.style.backgroundColor = "var(--color-danger)";
        }

        metricTimestamp.textContent = meta.timestamp ? new Date(meta.timestamp).toLocaleTimeString() : "-";
        
        // Scroll to dashboard
        dashboardSection.scrollIntoView({ behavior: "smooth" });
    }

    function updateRouteBadge(route, reasoning) {
        // Reset classes
        routeBadge.className = "route-badge";
        
        // Add specific class
        const normalized = route.toLowerCase().replace(/\s+/g, "-");
        routeBadge.classList.add(`badge-${normalized}`);
        routeBadge.textContent = route;
        
        // Update reasoning
        routeReasoning.textContent = reasoning;
    }

    // --- 6. Manual edits & Re-routing calculation ---
    saveFieldsBtn.addEventListener("click", async () => {
        showLoading("Re-calculating routing decisions based on edits...");
        
        // Gather form fields
        const formData = new FormData(extractedForm);
        const editedFields = {};
        
        for (const [key, value] of formData.entries()) {
            // Convert specific fields to float if numeric
            if (["estimated_damage", "initial_estimate"].includes(key)) {
                editedFields[key] = value.trim() !== "" ? parseFloat(value) : null;
            } else {
                editedFields[key] = value.trim() !== "" ? value : null;
            }
        }

        try {
            const response = await fetch("/api/re-evaluate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(editedFields)
            });

            if (!response.ok) throw new Error("Failed to re-evaluate routing");

            const result = await response.json();
            
            // Re-render only outputs while preserving raw document
            renderResult({
                extractedFields: result.extractedFields,
                missingFields: result.missingFields,
                consistencyWarnings: result.consistencyWarnings,
                recommendedRoute: result.recommendedRoute,
                reasoning: result.reasoning,
                metadata: {
                    ...result.metadata,
                    // Keep original mode but append "edited"
                    extraction_mode: (result.metadata.extraction_mode || "").includes("(Corrected)") 
                        ? result.metadata.extraction_mode 
                        : `${result.metadata.extraction_mode} (Corrected)`
                }
            });
        } catch (err) {
            showError("Re-calculation failed: " + err.message);
        } finally {
            hideLoading();
        }
    });

    clearBtn.addEventListener("click", () => {
        currentDocumentText = "";
        extractedForm.reset();
        latestJsonResponse = null;
        dashboardSection.classList.add("hidden");
        // Scroll back to top
        window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // --- 7. JSON Viewer Actions ---
    viewJsonBtn.addEventListener("click", () => {
        if (!latestJsonResponse) return;
        
        // Exclude raw_text from modal output to keep it cleaner
        const output = { ...latestJsonResponse };
        delete output.raw_text;
        
        jsonModalContent.textContent = JSON.stringify(output, null, 4);
        jsonModal.classList.remove("hidden");
    });

    function closeJsonModal() {
        jsonModal.classList.add("hidden");
    }

    closeJsonModalBtn.addEventListener("click", closeJsonModal);
    closeJsonBtnFooter.addEventListener("click", closeJsonModal);
    
    // Close modal when clicking outside card
    jsonModal.addEventListener("click", (e) => {
        if (e.target === jsonModal) {
            closeJsonModal();
        }
    });

    copyJsonBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(jsonModalContent.textContent)
            .then(() => {
                const originalText = copyJsonBtn.innerHTML;
                copyJsonBtn.innerHTML = '<i class="fa-solid fa-check"></i> Copied!';
                setTimeout(() => {
                    copyJsonBtn.innerHTML = originalText;
                }, 2000);
            })
            .catch(err => {
                showError("Failed to copy JSON: " + err.message);
            });
    });
});
