# HexNova — Enterprise Identity Verification & Document Tampering Platform

> **Smart India Hackathon (SIH 26188)** Prototype Architecture & Operator Setup Guide  
> **Visual System**: Premium Modern Purple Enterprise SaaS  
> **Backend Architecture**: FastAPI (Python 3.14) · SQLite/SQLAlchemy · PyTorch · OpenCV · Tesseract OCR  
> **Frontend Architecture**: Next.js 15 (React 19) · Tailwind CSS · Framer Motion  

---

## 📋 System Requirements & Prerequisites

- **Python**: 3.14.0+
- **Node.js**: 18.0.0+ / 20.0.0+ (npm 10+)
- **OS**: Windows 11 / Linux / macOS
- **System Libraries (Optional for OpenCV/OCR)**: Tesseract OCR (`tesseract` in system PATH for live OCR scanning)

---

## 🚀 Quick Start Instructions

### 1. Backend Setup & Startup

```bash
# Navigate to backend directory
cd backend

# Create & activate a Python 3.14 virtual environment (optional but recommended)
py -3.14 -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run automated backend test suite
py -3.14 -m pytest

# Start backend server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend API documentation will be accessible at: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup & Startup

```bash
# Navigate to frontend directory
cd frontend

# Install Node modules
npm install

# Run production build check
npm run build

# Start Next.js development server
npm run dev -- -p 3000
```

The enterprise web dashboard will be accessible at: `http://localhost:3000`

---

## 🔐 Pre-Configured Operator Credentials

| Role | Username | Default Password | Access Scope |
| :--- | :--- | :--- | :--- |
| **ADMIN** | `alokhibare99@gmail.com` | `alok@2007` | Full access: Screening, Verification Engine, Identity Management, Dataset Lab & Benchmark Evaluation Lab |
| **OFFICER** | `officer` | `officer123` | Operational access: Screening Desk & Identity Verification Engine |

---

## 🛠️ System Features & Verification Protocols

### 1. Multi-Signal Document Tampering Engine (`/screening/analyze`)
- **OCR Text Extraction**: Tesseract OCR field parsing and line structure verification.
- **Micro-Typography**: Morphological stroke width variance & baseline drift analysis.
- **Geometric Alignment**: Bounding box symmetry & margin density ratio check.
- **Color Uniformity**: CIELAB / RGB 4x4 patch color vector distribution.
- **Texture Noise Variance**: Laplacian patch noise variance & Canny edge analysis.
- **Compression / ELA**: Error Level Analysis (ELA) residuals for multi-pass JPEG detection.
- **Structural Similarity**: Template SSIM & PSNR reference comparison.
- **Portrait Integration**: Haar Cascade face detection & boundary continuity check.
- **Machine-Readable Check**: ICAO Doc 9303 MRZ parser & QR/Barcode decoder.
- **Deep Feature Embedding**: PyTorch ResNet feature vector manifold distance metric.

### 2. Fine-Grained Identity Verification Engine (`/verify`)
- **Normalisation & Hash Masking**: Normalises names, addresses, and ID numbers; computes SHA-256 digests.
- **Fuzzy Name Matching**: Levenshtein distance similarity scoring with thresholding.
- **DOB Check**: Exact date of birth validation against reference database.
- **Address Distance**: Spatial & string similarity scoring.
- **Duplicate Anomaly Detection**: Detects conflicting tokens registered across distinct names.
- **Categorical Outcomes**: `VERIFIED`, `VERIFIED_WITH_REVIEW`, `NEEDS_ADDITIONAL_VERIFICATION`, `SUSPICIOUS`, `REJECTED`.

### 3. Dataset & Reference Management (`/dataset`)
- **Sample Cataloging**: Ground truth annotation with bounding-box region tagging.
- **Identity Database**: Identity CRUD operations, token masking, and synthetic scenario seeding.
- **SIH Evaluation Lab**: Calculates Precision, Recall, Accuracy, F1 Score, and Confusion Matrix across labeled samples.

---

## 🧪 Automated Testing Commands

```bash
# Run all backend unit and integration tests
cd backend
py -3.14 -m pytest -v

# Run frontend build verification
cd frontend
npm run build
```
