document.addEventListener('DOMContentLoaded', () => {

    // --- DOM Elements ---
    const form = document.getElementById('upload-form');
    const analyzeBtn = document.getElementById('analyze-btn');
    const resetBtn = document.getElementById('reset-btn');

    const uploadSection = document.getElementById('upload-section');
    const loadingOverlay = document.getElementById('loading-overlay');
    const resultsSection = document.getElementById('results-section');

    const frontInput = document.getElementById('front_image');
    const backInput = document.getElementById('back_image');

    // --- File Upload Previews ---
    function setupFilePreview(inputId, previewId, boxId) {
        const input = document.getElementById(inputId);
        const preview = document.getElementById(previewId);
        const box = document.getElementById(boxId);

        // Click on box triggers input
        box.addEventListener('click', (e) => {
            if (e.target.tagName !== 'SPAN') { // prevent double click if clicked on the button
                input.click();
            }
        });

        // Handle file selection
        input.addEventListener('change', function () {
            if (this.files && this.files[0]) {
                const reader = new FileReader();
                reader.onload = function (e) {
                    preview.src = e.target.result;
                    preview.classList.add('active');
                    box.querySelector('.upload-content').style.opacity = '0.2';
                }
                reader.readAsDataURL(this.files[0]);
            }
        });

        // Drag and drop support
        box.addEventListener('dragover', (e) => {
            e.preventDefault();
            box.classList.add('dragover');
        });

        box.addEventListener('dragleave', () => {
            box.classList.remove('dragover');
        });

        box.addEventListener('drop', (e) => {
            e.preventDefault();
            box.classList.remove('dragover');

            if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                input.files = e.dataTransfer.files;
                // Dispatch change event to trigger preview
                const event = new Event('change');
                input.dispatchEvent(event);
            }
        });
    }

    setupFilePreview('front_image', 'front-preview', 'front-upload-box');
    setupFilePreview('back_image', 'back-preview', 'back-upload-box');

    // --- Form Submission & API Call ---
    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!frontInput.files[0] || !backInput.files[0]) {
            alert("Please upload both the front and back images of the product.");
            return;
        }

        // Show Loading
        uploadSection.classList.add('hidden');
        loadingOverlay.classList.remove('hidden');

        // Prepare FormData
        const formData = new FormData(form);

        try {
            const response = await fetch('/analyze', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || "Failed to analyze images.");
            }

            const data = await response.json();

            // Render Data
            renderResults(data);

            // Hide Loading, Show Results
            loadingOverlay.classList.add('hidden');
            resultsSection.classList.remove('hidden');

        } catch (error) {
            console.error("Analysis Error:", error);
            alert("An error occurred during analysis: " + error.message);
            // Revert UI
            loadingOverlay.classList.add('hidden');
            uploadSection.classList.remove('hidden');
        }
    });

    // --- Render Results ---
    function renderResults(data) {

        // 0. Update Header with Product Info
        const resultsHeader = document.querySelector('.results-header h2');
        let titleText = "Analysis Results";

        if (data.brand_name && data.product_name) {
            titleText = `${data.brand_name} ${data.product_name} Analysis`;
        } else if (data.product_name) {
            titleText = `${data.product_name} Analysis`;
        } else if (data.brand_name) {
            titleText = `${data.brand_name} Product Analysis`;
        }

        resultsHeader.textContent = titleText;

        // 1. Risk Banner
        const riskValue = document.getElementById('risk-value');
        const riskSummary = document.getElementById('risk-summary');
        const riskBanner = document.getElementById('risk-banner');
        const riskIcon = document.getElementById('risk-icon');

        // Clean up previous classes
        riskBanner.className = 'risk-banner glass-card';

        riskValue.textContent = data.overall_risk_score + " RISK";
        riskSummary.textContent = data.summary;

        const scoreLower = data.overall_risk_score.toLowerCase();
        if (scoreLower.includes('high')) {
            riskBanner.classList.add('risk-high');
            riskIcon.innerHTML = '<i class="ph-fill ph-warning-octagon"></i>';
        } else if (scoreLower.includes('moderate')) {
            riskBanner.classList.add('risk-moderate');
            riskIcon.innerHTML = '<i class="ph-fill ph-warning"></i>';
        } else {
            riskBanner.classList.add('risk-low');
            riskIcon.innerHTML = '<i class="ph-fill ph-check-circle"></i>';
        }

        // 2. Claim Verifications
        const claimsContainer = document.getElementById('claims-container');
        claimsContainer.innerHTML = '';

        if (data.claim_verification && data.claim_verification.length > 0) {
            data.claim_verification.forEach(cv => {

                let badgeClass = 'status-info';
                let icon = 'ph-info';

                const statusL = cv.status.toLowerCase();
                if (statusL.includes('verified')) {
                    badgeClass = 'status-verified';
                    icon = 'ph-check-circle';
                } else if (statusL.includes('misleading')) {
                    badgeClass = 'status-misleading';
                    icon = 'ph-warning';
                } else if (statusL.includes('contradiction')) {
                    badgeClass = 'status-contradiction';
                    icon = 'ph-warning-octagon';
                }

                const claimHtml = `
                    <div class="claim-item">
                        <div class="claim-header">
                            <span class="claim-text">"${cv.claim}"</span>
                            <span class="badge ${badgeClass}">${cv.status}</span>
                        </div>
                        <div class="claim-reason">
                            <i class="ph ${icon}"></i>
                            <span>${cv.reason}</span>
                        </div>
                    </div>
                `;
                claimsContainer.insertAdjacentHTML('beforeend', claimHtml);
            });
        } else {
            claimsContainer.innerHTML = '<p class="claim-reason">No marketing claims detected on the front package.</p>';
        }

        // 3. Nutritional Insights
        document.getElementById('insight-text').textContent = data.nutritional_insights;

        // Render warning badges based on the insights boolean flags
        // (FastAPI model isn't returning these directly in the root JSON in the current main.py implementation, 
        // it returns 'nutritional_insights' as a string. But we'll build the UI for it if we modify the backend later
        // Currently, we'll just parse the insight string to create pseudo-badges if keywords exist)

        const badgesContainer = document.getElementById('warning-badges');
        badgesContainer.innerHTML = '';
        const insightStrL = data.nutritional_insights.toLowerCase();

        if (insightStrL.includes('high sugar')) badgesContainer.insertAdjacentHTML('beforeend', '<span class="badge status-misleading">High Sugar</span>');
        if (insightStrL.includes('high sodium')) badgesContainer.insertAdjacentHTML('beforeend', '<span class="badge status-misleading">High Sodium</span>');
        if (insightStrL.includes('high fat')) badgesContainer.insertAdjacentHTML('beforeend', '<span class="badge status-misleading">High Fat</span>');
        if (insightStrL.includes('healthy') || insightStrL.includes('suitable')) badgesContainer.insertAdjacentHTML('beforeend', '<span class="badge status-verified">Generally Healthy</span>');


        // 3.5 Regulatory Compliance
        const compContainer = document.getElementById('compliance-container');
        if (compContainer) {
            compContainer.innerHTML = '';
            
            if (data.compliance_checks && data.compliance_checks.length > 0) {
                data.compliance_checks.forEach(check => {
                    let badgeClass = 'status-info';
                    let icon = 'ph-info';
                    
                    const statusL = check.status.toLowerCase();
                    if (statusL.includes('non-compliant')) {
                        badgeClass = 'status-contradiction';
                        icon = 'ph-warning-octagon';
                    } else if (statusL.includes('warning')) {
                        badgeClass = 'status-misleading';
                        icon = 'ph-warning';
                    } else if (statusL.includes('compliant')) {
                        badgeClass = 'status-verified';
                        icon = 'ph-check-circle';
                    }

                    const html = `
                        <div class="claim-item">
                            <div class="claim-header">
                                <span class="claim-text">${check.authority} Guidelines</span>
                                <span class="badge ${badgeClass}">${check.status}</span>
                            </div>
                            <div class="claim-reason">
                                <i class="ph ${icon}"></i>
                                <span>${check.explanation}</span>
                            </div>
                        </div>
                    `;
                    compContainer.insertAdjacentHTML('beforeend', html);
                });
            } else {
                compContainer.innerHTML = '<p class="claim-reason">No compliance data available.</p>';
            }
        }


        // 4. Simplified Ingredients Table
        const ingredientsBody = document.getElementById('ingredients-table-body');
        ingredientsBody.innerHTML = '';

        if (data.ingredients_simplified && data.ingredients_simplified.length > 0) {
            data.ingredients_simplified.forEach(ing => {

                let rowHtml = `
                    <tr>
                        <td><strong>${ing.ingredient}</strong></td>
                        <td>${ing.simplified_explanation}</td>
                        <td>
                            <span class="badge ${getRiskBadgeClass(ing.risk_level)}">
                                ${ing.risk_level}
                            </span>
                        </td>
                    </tr>
                `;
                ingredientsBody.insertAdjacentHTML('beforeend', rowHtml);
            });
        } else {
            ingredientsBody.innerHTML = '<tr><td colspan="3">Failed to extract legible ingredients.</td></tr>';
        }

        // 5. Raw Nutritional Values Table
        const nutritionBody = document.getElementById('nutrition-table-body');
        nutritionBody.innerHTML = '';

        if (data.nutrition_values && Object.keys(data.nutrition_values).length > 0) {
            for (const [key, value] of Object.entries(data.nutrition_values)) {
                let rowHtml = `
                    <tr>
                        <td>${key}</td>
                        <td>${value}</td>
                    </tr>
                `;
                nutritionBody.insertAdjacentHTML('beforeend', rowHtml);
            }
        } else {
            nutritionBody.innerHTML = '<tr><td colspan="2">No nutritional table detected.</td></tr>';
        }

    }

    // Helper for Ingredient Risk colors
    function getRiskBadgeClass(level) {
        if (!level) return 'status-info';
        const l = level.toLowerCase();
        if (l.includes('high')) return 'status-contradiction';
        if (l.includes('mod')) return 'status-misleading';
        if (l.includes('low')) return 'status-verified';
        return 'status-info';
    }


    // --- Reset Flow ---
    resetBtn.addEventListener('click', () => {
        // Hide results, show upload
        resultsSection.classList.add('hidden');
        uploadSection.classList.remove('hidden');

        // Reset Form & Previews
        form.reset();
        document.getElementById('front-preview').src = "";
        document.getElementById('front-preview').classList.remove('active');
        document.getElementById('front-upload-box').querySelector('.upload-content').style.opacity = '1';

        document.getElementById('back-preview').src = "";
        document.getElementById('back-preview').classList.remove('active');
        document.getElementById('back-upload-box').querySelector('.upload-content').style.opacity = '1';
    });

});
