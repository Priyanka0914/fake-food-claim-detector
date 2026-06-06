# Fake Food Claim Detector - Architecture & Technical Details

This document provides an in-depth explanation of the working pipeline, architecture, and the technologies used to build the **Fake Food Claim Detector**.

---

## 1. Project Overview
The Fake Food Claim Detector is an AI-powered web application designed to analyze food packaging images. The system compares the marketing claims made on the front of a package against the actual ingredients and nutritional information listed on the back. It computes an overall risk score, flags misleading claims, and evaluates the product against global health standards (WHO & FSSAI).

---

## 2. The Tech Stack

### Backend Technologies
*   **FastAPI (Python):** 
    *   **Why it's used:** FastAPI is a modern, fast (high-performance) web framework. It supports asynchronous programming (`async/await`), making it highly efficient for handling long-running AI API calls (like sending images to Gemini) without blocking the main thread.
    *   **Role:** Acts as the primary backend server, exposing the `/analyze` POST endpoint, routing data between microservices, and serving the static frontend files.
*   **Pydantic:** 
    *   **Why it's used:** Used extensively for data validation and settings management natively within FastAPI.
    *   **Role:** Ensures that the data passed between the frontend, the backend, and the LLM strictly adheres to predefined schemas (e.g., `AnalysisResponse`, `ComplianceCheck`).
*   **Google Gemini 2.5 Flash (via `google-genai`):**
    *   **Why it's used:** An incredibly fast, multimodal Large Language Model specifically tuned for complex reasoning and reading comprehension.
    *   **Role:** Serves as the core "brain" of the application. It extracts structured JSON data from messy OCR strings and evaluates complex food science logic (e.g., matching "No Sugar" claims against hidden chemical names for sugar).
*   **Tesseract OCR (`pytesseract`):**
    *   **Why it's used:** An open-source Optical Character Recognition engine.
    *   **Role:** The first pass at reading text from user-uploaded images.
*   **Pillow (`PIL`):** 
    *   **Why it's used:** The standard Python imaging library.
    *   **Role:** Opens and processes the uploaded byte streams into image objects that Tesseract and Gemini can read.

### Frontend Technologies
*   **Vanilla HTML5 / CSS3 / JavaScript (ES6+):**
    *   **Why it's used:** To maintain a lightweight, fast, and framework-less architecture. This prevents the overhead of complex build tools (like Webpack or Vite) while allowing absolute control over DOM manipulation and API fetching.
*   **Glassmorphism CSS Design:**
    *   **Why it's used:** A modern UI trend characterized by translucent, frosted-glass-like elements built using CSS `backdrop-filter: blur()`. It provides a premium, state-of-the-art aesthetic.
*   **Phosphor Icons & Google Fonts (`Inter`, `Outfit`):**
    *   **Role:** Used to create a highly legible, clean typographic hierarchy and intuitive visual cues.

---

## 3. The 7-Step Analysis Pipeline (How it works under the hood)

When a user clicks **"Standard Analysis"**, the following asynchronous pipeline executes in `main.py`:

### Step 1: Image Processing & Multi-tier OCR
The frontend sends the front and back images via `Multipart/FormData`. The system first attempts to use **Tesseract OCR** to extract raw text strings from the images. 
*   **Smart Fallback System:** Because food packaging is often glossy, curved, or uses complex fonts, Tesseract occasionally fails. If Tesseract extracts less than 10 characters, `ocr_service.py` automatically falls back to **Gemini Vision**, asking the multimodal LLM to directly "look" at the image and transcribe the text natively.

### Step 2: Extracting Marketing Claims (Front Package)
Using the text extracted from the front image, the `llm_service.py` prompts Gemini to identify and isolate every marketing claim (e.g., "100% Natural", "Zero Trans Fat", "High in Protein"). It returns this as a structured JSON list.

### Step 3: Ingredient Reconstruction & Simplification (Back Package)
Using the back image text, Gemini is prompted to reconstruct the messy, often comma-separated ingredient list. It then performs a "simplification pass," translating complex chemical additives (e.g., "E300", "Maltodextrin") into plain English (e.g., "Vitamin C", "Hidden Sugar") and assigns a preliminary risk level to each individual ingredient.

### Step 4: Nutritional Parsing (Back Package)
Gemini extracts the tabular nutritional data (Calories, Fat, Sodium, Sugar, etc.) directly from the OCR text, outputting a precise `Dict[str, str]` JSON object.

### Step 5: Claim Verification Logic
This is the core food-science engine in `verification_service.py`. The backend sends the extracted Claims (Step 2), Ingredients (Step 3), and Nutrition Data (Step 4) back to Gemini in one massive context window.
*   **The Task:** Gemini acts as a food scientist, cross-referencing the claims against the ingredients. If a product claims "No Added Sugar" but the ingredients list "High Fructose Corn Syrup", the AI flags it as a **Contradiction** or **Misleading**.

### Step 6: Global Regulatory Compliance (FSSAI & WHO)
The system leverages AI to run compliance checks.
*   **Nutritional Insights:** Generates broad boolean flags (e.g., `high_sodium`, `high_sugar`).
*   **FSSAI & WHO Check:** The system prompts the LLM to act as a regulatory auditor, checking if the product's additives and sugar/sodium ratios breach daily recommended thresholds defined by the **World Health Organization (WHO)** or the **Food Safety and Standards Authority of India (FSSAI)**. 

### Step 7: Risk Calculation & JSON Response
Finally, the backend calculates an **Overall Risk Score** (Low, Moderate, High) based heavily on whether there were direct contradictions in Step 5 or regulatory failures in Step 6. 
The entire package of data is serialized via a Pydantic `AnalysisResponse` model, returned to the frontend via a JSON HTTP Response, and dynamically injected into the Glassmorphic DOM by `script.js`.
