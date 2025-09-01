document.addEventListener("DOMContentLoaded", () => {
  // Get all DOM elements with null checks
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  const browseBtn = document.getElementById("browseBtn");
  const analyzeBtn = document.getElementById("analyzeBtn");
  const loading = document.getElementById("loading");
  const results = document.getElementById("results");
  const downloadPdfBtn = document.getElementById("downloadPdfBtn");
  const themeToggle = document.getElementById("themeToggle");

  const rTitle = document.getElementById("r-title");
  const rSummary = document.getElementById("r-summary");
  const rFindings = document.getElementById("r-findings");
  const rRecommendations = document.getElementById("r-recommendations");
  const rRedFlags = document.getElementById("r-redflags");
  const rDisclaimer = document.getElementById("r-disclaimer");

  // Check if all required elements exist
  if (!dropzone || !fileInput || !analyzeBtn || !results) {
    console.error("Critical DOM elements not found!");
    return;
  }

  let selectedFile = null;
  let pdfDownloadUrl = null;

  // Theme toggle
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      document.body.classList.toggle("light");
    });
  }

  // Browse file
  if (browseBtn && fileInput) {
    browseBtn.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", (e) =>
      handleFileSelection(e.target.files[0])
    );
  }

  // Drag & drop
  if (dropzone) {
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("hover");
    });
    
    dropzone.addEventListener("dragleave", () =>
      dropzone.classList.remove("hover")
    );
    
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("hover");
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        handleFileSelection(e.dataTransfer.files[0]);
      }
    });
  }

  function handleFileSelection(file) {
    if (!file) return;
    
    selectedFile = file;
    if (analyzeBtn) analyzeBtn.disabled = false;
    
    const dropzoneHeading = dropzone.querySelector("h2");
    if (dropzoneHeading) {
      dropzoneHeading.textContent = `Selected: ${selectedFile.name}`;
    }
  }

  // Analyze function with enhanced error handling
  if (analyzeBtn) {
    analyzeBtn.addEventListener("click", async () => {
      if (!selectedFile) {
        alert("Please select a file first.");
        return;
      }

      if (loading) loading.classList.remove("hidden");
      if (analyzeBtn) analyzeBtn.disabled = true;
      if (results) results.classList.add("hidden");
      if (downloadPdfBtn) downloadPdfBtn.classList.add("hidden");

      try {
        const formData = new FormData();
        formData.append("file", selectedFile);

        console.log("Sending request to server...");
        
        const res = await fetch("/analyze-report", {
          method: "POST",
          body: formData,
        });
        
        // Debugging: log the raw response
        const responseText = await res.text();
        console.log("Raw response:", responseText);

        if (!res.ok) {
          let errorMessage = `Server error: ${res.status}`;
          try {
            const errorData = JSON.parse(responseText);
            errorMessage = errorData.error || errorMessage;
          } catch (e) {
            // If not JSON, use the raw text
            if (responseText) {
              errorMessage = responseText.length > 100 
                ? responseText.substring(0, 100) + "..." 
                : responseText;
            }
          }
          throw new Error(errorMessage);
        }

        try {
          const data = JSON.parse(responseText);
          console.log("Parsed data:", data);
          
          // Update all sections with consistent formatting
          if (rTitle) rTitle.textContent = data.title || "Medical Report Summary";
          
          // Format each section with appropriate styling
          if (rSummary) formatSection(rSummary, data.summary_points, "summary");
          if (rFindings) formatSection(rFindings, data.findings_points, "findings");
          if (rRecommendations) formatSection(rRecommendations, data.recommendations, "recommendations");
          if (rRedFlags) formatSection(rRedFlags, data.red_flags, "redflags");
          
          // Format disclaimer separately
          if (rDisclaimer) formatDisclaimer(rDisclaimer, data.disclaimer);

          if (data.pdf_id) {
            pdfDownloadUrl = `/download-pdf/${data.pdf_id}`;
            if (downloadPdfBtn) {
              downloadPdfBtn.setAttribute("href", pdfDownloadUrl);
              downloadPdfBtn.classList.remove("hidden");
            }
          }

          if (results) results.classList.remove("hidden");
          
        } catch (e) {
          console.error("JSON parse error:", e, "Response text:", responseText);
          throw new Error("Invalid JSON response from server. Check console for details.");
        }
        
      } catch (err) {
        console.error("Analysis error:", err);
        alert("Error: " + err.message);
      } finally {
        if (loading) loading.classList.add("hidden");
        if (analyzeBtn) analyzeBtn.disabled = false;
      }
    });
  }

  function formatSection(container, items, sectionType) {
    if (!container) return;
    
    container.innerHTML = "";
    
    if (!items || items.length === 0) {
      const message = document.createElement("div");
      message.className = "no-items-message";
      message.textContent = "No significant items identified in this section.";
      container.appendChild(message);
      return;
    }
    
    items.forEach((item) => {
      const itemDiv = document.createElement("div");
      itemDiv.className = `report-item ${sectionType}-item`;
      
      if (typeof item === 'object' && item !== null) {
        // Format medical data objects
        let htmlContent = "";
        
        if (item.test || item.result) {
          // Medical test result format
          htmlContent = `
            <div class="medical-test">
              ${item.test ? `<strong class="test-name">${item.test}</strong>` : ''}
              ${item.result ? `<div class="test-result">Result: <span class="result-value">${item.result}</span></div>` : ''}
              ${item.interpretation ? `<div class="interpretation ${getInterpretationClass(item.interpretation)}">${item.interpretation}</div>` : ''}
              ${item.reference_range ? `<div class="reference-range">Normal Range: ${item.reference_range}</div>` : ''}
            </div>
          `;
        } else {
          // Generic object format
          htmlContent = Object.entries(item)
            .map(([key, value]) => 
              `<div class="key-value"><strong>${formatKey(key)}:</strong> ${value}</div>`
            )
            .join('');
        }
        
        itemDiv.innerHTML = htmlContent;
        
      } else {
        // Regular text items with bullet points
        const text = String(item);
        itemDiv.innerHTML = `
          <div class="text-item">
            <span class="bullet">•</span>
            <span class="item-text">${text}</span>
          </div>
        `;
      }
      
      container.appendChild(itemDiv);
    });
  }

  function formatDisclaimer(container, disclaimerText) {
    if (!container) return;
    
    container.innerHTML = "";
    
    if (!disclaimerText) {
      disclaimerText = "This analysis is for educational purposes only. Always consult with a healthcare professional for medical advice.";
    }
    
    const disclaimerDiv = document.createElement("div");
    disclaimerDiv.className = "disclaimer-box";
    disclaimerDiv.innerHTML = `
      <div class="disclaimer-icon">⚠️</div>
      <div class="disclaimer-text">${disclaimerText}</div>
    `;
    
    container.appendChild(disclaimerDiv);
  }

  function getInterpretationClass(interpretation) {
    if (!interpretation || typeof interpretation !== 'string') return '';
    
    const lowerInterpretation = interpretation.toLowerCase();
    if (lowerInterpretation.includes('high') || lowerInterpretation.includes('elevated')) {
      return 'interpretation-high';
    } else if (lowerInterpretation.includes('low') || lowerInterpretation.includes('reduced')) {
      return 'interpretation-low';
    } else if (lowerInterpretation.includes('normal') || lowerInterpretation.includes('within range')) {
      return 'interpretation-normal';
    }
    return '';
  }

  function formatKey(key) {
    if (!key) return '';
    
    // Convert snake_case or camelCase to Title Case
    return key
      .replace(/_/g, ' ')
      .replace(/([A-Z])/g, ' $1')
      .replace(/^./, str => str.toUpperCase())
      .trim();
  }

  // Add debug function to check what's happening
  console.log("Medical Report Analyzer JavaScript loaded successfully");
});