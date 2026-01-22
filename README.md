# 🏦 TraceComply: Regulatory Traceability System

> **AI-Powered Compliance Verification with Hybrid Extraction (LLM + Regex) & Deterministic Decisions**

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://python.org)
[![Ollama](https://img.shields.io/badge/LLM-Ollama-green.svg)](https://ollama.com)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-teal.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/Frontend-React-61DAFB.svg)](https://reactjs.org)

---

## 📋 Table of Contents

- [Problem Statement](#-problem-statement)
- [Solution Overview](#-solution-overview)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Pipeline Deep Dive](#-pipeline-deep-dive)
- [Explainability &amp; Determinism](#-explainability--determinism)
- [Technology Stack](#-technology-stack)
- [Installation](#-installation)
- [Usage](#-usage)
- [Frontend Dashboard](#-frontend-dashboard)
- [API Reference](#-api-reference)
- [Sample Output](#-sample-output)
- [Limitations &amp; Future Work](#-limitations--future-work)

---

## 🎯 Problem Statement

**PS-4: Build an AI system that connects the dots between regulatory text, internal policies, and system rules to prove that the bank is compliant — and highlight misalignments that pose regulatory or operational risk.**

### The Challenge

When regulators audit a bank, they ask deceptively simple but critical questions:

| Question                                                                    | Challenge                                           |
| --------------------------------------------------------------------------- | --------------------------------------------------- |
| *Where is this regulatory requirement reflected in your internal policy?* | Policies live in Word docs, regulations in PDFs     |
| *Where is it coded in your underwriting systems?*                         | System rules in Excel, different naming conventions |
| *Are there gaps or weakened controls?*                                    | No single source of truth                           |
| *Show me the end-to-end trace.*                                           | Manual, error-prone, time-consuming                 |

### Why This Is Hard

- Documents exist in **different formats** (PDF, DOCX, XLSX)
- Written in **different styles** (Legal vs. Procedural vs. Technical)
- **Natural Language Ambiguity** (e.g., "5% discount" vs "DiscountRate = 0.05")
- **No explicit connections** between them

---

## 💡 Solution Overview

The Bank Compliance Engine is a **hybrid AI system** that combines:

| Component                                 | Purpose                                                                                                                            |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Hybrid Extraction (LLM + Regex)** | **NEW**: Combines Semantic understanding with Regex precision to capture messy natural language rules (e.g., "5% discount"). |
| **Fuzzy String Matching**           | Fast, deterministic parameter matching                                                                                             |
| **Numeric Comparison Engine**       | Validates logical compliance (e.g.,`Policy(80%) <= Reg(85%)`)                                                                    |
| **Scope Analysis**                  | Checks if rules apply to the same audience (e.g., "Landlords" vs "Farmers")                                                        |

### Core Philosophy

> **"AI assists, Logic decides"**

We use LLMs to *understand* text structure, but we use **Regex and Python Code** to *extract* critical numbers and *decide* compliance. This ensures 100% determinism.

---

## ✨ Key Features

### 🎯 Hybrid Extraction (Robustness)

We don't just rely on LLMs. Our **Regex Enrichment Layer** scans text for:

- Percentages (e.g., "5% discount", "capped at 80%")
- Dates (e.g., "after 2005")
- Boolean logic (e.g., "must be required")
  This ensures that even if the LLM hallucinates or misses a number, the code catches it.

### 🎯 Explainable Decisions

Every compliance finding includes:

- The specific regulatory threshold
- The matching policy/system rule
- The exact comparison performed
- Clear PASS/FAIL reasoning

### 🔒 Deterministic Compliance

No black-box AI decisions:

- Numeric comparisons are deterministic
- Threshold operators (≤, ≥, =) are explicitly handled
- Edge cases are documented, not hidden

### 🤖 Intelligent Matching

Hybrid matching strategy:

- **String similarity ≥ 70%**: Direct match (fast, deterministic)
- **String similarity 30-70%**: LLM verification (accurate, semantic)
- **String similarity < 30%**: No match (prevents false positives)

### 📊 Audit-Ready Reports

Generate compliance reports that auditors can verify:

- Clear pass/fail status
- Detailed explanations
- Source traceability

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    BANK COMPLIANCE ENGINE                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    FRONTEND (React + Vite)               │   │
│  │  • File Upload Interface                                 │   │
│  │  • Processing Status                                     │   │
│  │  • Gap Analysis Dashboard                                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    BACKEND (FastAPI)                     │   │
│  │  • File Upload Endpoint                                  │   │
│  │  • Pipeline Orchestration                                │   │
│  │  • Results API                                           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              COMPLIANCE PIPELINE (4 Steps)               │   │
│  │                                                          │   │
│  │  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌─────┐│   │
│  │  │ Extract  │───▶│ Hybrid   │───▶│ Hybrid   │───▶│Final││   │
│  │  │ (s1)     │    │ Process  │    │  Extract │    │Check││   │
│  │  │          │    │ (s2)     │    │  (s3)    │    │(s4) ││   │
│  │  └──────────┘    └──────────┘    └──────────┘    └─────┘│   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    LLM (Ollama Local)                    │   │
│  │                    Model: qwen2.5:3b-instruct            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Pipeline Deep Dive

### Step 1: Document Extraction (`s1_extract.py`)

**Purpose**: Extract raw text from different document formats using `pdfplumber`, `python-docx`, and `openpyxl`.

---

### Step 2 & 3: Hybrid Rule Extraction (`s2_llm_process.py` & `s3_bank_ext.py`)

**Purpose**: Transform unstructured text into structured, comparable rules.

**The Hybrid Approach**:

1. **Smart Chunking**: Splits text into logical sections.
2. **LLM Extraction**: Uses `qwen2.5:3b` to identify the rule structure (ID, Category, Description).
3. **Regex Enrichment (Crucial Step)**:
   * A code layer scans the description for **numbers, percentages, and dates**.
   * It forcefully extracts values like *"5% discount"* into a standard schema:
     ```json
     { "parameter": "discount_rate", "value": "5", "value_numeric": 5.0, "unit": "%" }
     ```
   * This guarantees that values are available for comparison even if the LLM misses them.

**Guaranteed Output Schema**:

```json
{
    "clause_id": "REG-AGRI-001",
    "description": "Farmers registered after 2003 get 5% discount",
    "thresholds": [
        {
            "parameter": "registration_year",
            "value": "2003",
            "value_numeric": 2003.0,
            "operator": "GT",
            "unit": "year"
        },
        {
            "parameter": "discount_rate",
            "value": "5",
            "value_numeric": 5.0,
            "operator": "EQUALS",
            "unit": "%"
        }
    ]
}
```

---

### Step 4: Compliance Comparison (`s4_final.py`)

**Purpose**: Compare regulatory rules against bank policies and system rules.

**Logic**:

1. **Match Parameters**: Uses fuzzy logic to match `discount_rate` (Reg) to `agri_discount` (Policy).
2. **Numeric Check**:
   * Uses `value_numeric` for math.
   * `Policy(5.0) == Reg(5.0)` -> **PASS**.
   * `Policy(80.0) > Reg(75.0)` -> **FAIL** (Rule violation).
3. **Scope Check**:
   * Compares `applies_to` fields.
   * Warns if scopes diverge (e.g., "Landlords" vs "Farmers").

---

## 🔍 Explainability & Determinism

### Every Decision Is Traceable

For each regulatory requirement, the system outputs:

```
Regulatory Clause: Retail Mortgage Lending Standards Act (REG-MORT-002)
Compliant with Bank Policy: No
Compliant with System Rules: No
Explanation: 
  Policy: ltv_highest_risk_max [POLICY-001]: ✗ FAIL: allows 80.0, reg caps at 75.0
  System: ltv_highest_risk_max [SYS-R-100]: ✗ FAIL: allows 80.0, reg caps at 75.0
```

---

## 🛠️ Technology Stack

### Backend

| Technology                    | Purpose             |
| ----------------------------- | ------------------- |
| **Python 3.9+**         | Core language       |
| **FastAPI**             | REST API framework  |
| **Ollama**              | Local LLM inference |
| **qwen2.5:3b-instruct** | LLM model           |
| **pdfplumber**          | PDF extraction      |
| **python-docx**         | DOCX extraction     |
| **openpyxl**            | XLSX extraction     |
| **langchain-ollama**    | LLM integration     |

### Frontend

| Technology             | Purpose                 |
| ---------------------- | ----------------------- |
| **React 19**     | UI framework            |
| **Vite 7**       | Build tool              |
| **TypeScript**   | Type safety             |
| **axios**        | HTTP client             |
| **recharts**     | Charts & visualizations |
| **lucide-react** | Icons                   |

---

## 📦 Installation

### Prerequisites

- Python 3.9+
- Node.js 18+
- [Ollama](https://ollama.com) installed

### 1. Clone the repository

```bash
git clone <repo-url>
cd bank-compliance-engine
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Install and start Ollama

```bash
# Install Ollama (macOS)
brew install ollama

# Start Ollama server
ollama serve

# Pull the model (in another terminal)
ollama pull qwen2.5:3b-instruct
```

### 4. Install frontend dependencies

```bash
cd frontend
npm install
```

---

## 🚀 Usage

### Option 1: Using the Web Interface

**Terminal 1 - Start Backend:**

```bash
python -m uvicorn api:app --host 0.0.0.0 --port 8000
```

**Terminal 2 - Start Frontend:**

```bash
cd frontend
npm run dev
```

**Terminal 3 - Ensure Ollama is running:**

```bash
ollama serve
```

Then open **http://localhost:5173** in your browser.

### Option 2: Using the CLI

```bash
python main.py
```

This runs the full pipeline sequentially:

1. Extract documents
2. Process regulatory rules
3. Extract bank policies & system rules
4. Generate compliance report

---

## 📊 Sample Output (Agriculture Use Case)

| Regulatory Clause                    | Policies       | System         | Explanation                                                                                                                                   |
| ------------------------------------ | -------------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| **REG-AGRI-001** (5% Discount) | **FAIL** | **FAIL** | **Scope Mismatch**: "Landlords" (Policy) != "Agricultural Industry" (Reg). **Values**: 5% vs 5% (Match), but scope prevents pass. |

---

## 📁 Repository Structure

```
bank-compliance-engine/
├── api.py                    # FastAPI backend
├── main.py                   # CLI orchestrator
├── requirements.txt          # Python dependencies
├── README.md                 # This file
│
├── src/
│   ├── s1_extract.py         # Document extraction
│   ├── s2_llm_process.py     # Regulatory extraction + Regex Enrichment
│   ├── s3_bank_ext.py        # Policy extraction + Regex Enrichment
│   └── s4_final.py           # Compliance comparison engine
│
├── frontend/                 # React Frontend
│
├── data/
│   ├── raw/                  # Input files
│   ├── processed/            # Extracted text
│   └── final_jsons/          # JSON outputs & CSV report
```

---

<p align="center">
  <b>Bank Compliance Engine</b><br>
  <i>Making compliance explainable, deterministic, and automated.</i>
</p>
