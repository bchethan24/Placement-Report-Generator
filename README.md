# Placement Report Generator

<p align="center">
  <strong>A web-based tool for creating structured, professional placement reports.</strong>
  <br />
  Generate downloadable PDF and Word reports with OCR-assisted image extraction.
  <br /><br />
  <a href="https://placement-report-generator.onrender.com/">
    <img src="https://img.shields.io/badge/Live%20Website-Open%20App-16a34a?style=for-the-badge" alt="Live Website" />
  </a>
  <a href="https://github.com/bchethan24/Placement-Report-Generator">
    <img src="https://img.shields.io/badge/GitHub-Source%20Code-181717?style=for-the-badge&logo=github" alt="GitHub Repository" />
  </a>
</p>

---

## Overview

**Placement Report Generator** is a web application designed to simplify the preparation of placement-related reports. It allows users to enter company, job profile, eligibility, selection process, interview, and compensation details through a structured form.

The application also supports Optical Character Recognition (OCR) to extract text from uploaded images, reducing manual data entry. Completed reports can be generated and downloaded in PDF and DOCX formats.

The application is built using Python and FastAPI, with a browser-based interface, and is deployed online using Render.

## Live Application

**Try the application here:**

### https://placement-report-generator.onrender.com/

The application is publicly accessible through the live website.

## Features

- **Structured Report Creation:** Enter company information, job profiles, locations, departments, eligibility criteria, and placement details.
- **OCR-Based Text Extraction:** Extract text from uploaded images using Tesseract OCR.
- **Job Description Processing:** Upload job-description images and extract their text for editing.
- **Test Information Extraction:** Extract written-test details from image uploads.
- **Editable Report Details:** Review and modify extracted information before generating reports.
- **PDF Generation:** Create professionally formatted PDF placement reports.
- **Word Document Generation:** Generate editable DOCX reports.
- **Live Preview:** Review report information through the browser interface.
- **Input Validation:** Validate report fields before document generation.
- **Responsive Interface:** Access the application through a modern web browser.

## Application Workflow

1. Open the live application.
2. Enter organisation and job profile details.
3. Provide eligibility and shortlisting information.
4. Enter online assessment, written-test, and interview details.
5. Upload relevant images when OCR extraction is required.
6. Review and edit the extracted information.
7. Generate the placement report.
8. Download the report in PDF or DOCX format.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python |
| Web Framework | FastAPI |
| ASGI Server | Uvicorn |
| Frontend | HTML, CSS, JavaScript |
| OCR Engine | Tesseract OCR |
| OCR Integration | Pytesseract |
| Image Processing | Pillow |
| PDF Generation | ReportLab |
| Word Document Generation | python-docx |
| Data Validation | Pydantic |
| Deployment | Render |
| Containerisation | Docker |
| Version Control | Git and GitHub |

## Project Structure

```text
Placement-Report-Generator/
│
├── artifacts/
│   └── placement-report-generator/
│       ├── app.py
│       ├── index.html
│       └── public/
│
├── lib/
├── scripts/
├── src/
├── Dockerfile
├── requirements.txt
├── pyproject.toml
├── .gitignore
└── README.md
```

### Important Files

- `app.py` – Contains FastAPI routes, OCR processing, input validation, and PDF/DOCX generation.
- `index.html` – Contains the web application interface and browser-side functionality.
- `requirements.txt` – Lists the Python dependencies.
- `Dockerfile` – Defines the container environment used for deployment.
- `README.md` – Project documentation.

## Installation and Local Setup

Follow these steps to run the application on your local machine.

### Prerequisites

Install the following:

- Python 3.11 or later
- Git
- Tesseract OCR
- A modern web browser

### 1. Clone the Repository

```bash
git clone https://github.com/bchethan24/Placement-Report-Generator.git
```

### 2. Navigate to the Project Directory

```bash
cd Placement-Report-Generator
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

### 4. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 5. Install Tesseract OCR

Install Tesseract OCR for Windows using the UB Mannheim distribution:

https://github.com/UB-Mannheim/tesseract/wiki

Ensure the Tesseract executable is available in your system PATH.

Verify the installation:

```powershell
tesseract --version
```

If Tesseract is installed but not available in PATH, configure its executable location in the application using Pytesseract's `tesseract_cmd` setting.

### 6. Run the Application

From the project root directory, execute:

```powershell
uvicorn app:app --app-dir artifacts/placement-report-generator --host 127.0.0.1 --port 8000 --reload
```

### 7. Open the Application

Visit:

http://127.0.0.1:8000

The application should now be available locally.

## API Endpoints

The FastAPI backend provides the following endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serves the web application |
| GET | `/healthz` | Health-check endpoint |
| POST | `/ocr` | Extracts text from uploaded images |
| POST | `/reports/pdf` | Generates a PDF report |
| POST | `/reports/pdf-with-image` | Generates a PDF report with image input |
| POST | `/reports/docx` | Generates a Word report |
| POST | `/reports/docx-with-image` | Generates a Word report with image input |

Interactive API documentation is available at:

http://127.0.0.1:8000/docs

## Deployment

The application is deployed on **Render** using Docker.

Deployment configuration includes:

- Python runtime environment.
- Tesseract OCR installation.
- Required Python packages.
- Uvicorn application server.
- Render-provided dynamic port configuration.

The application source code is maintained on GitHub, and the deployed service uses the `main` branch.

**Live URL:** https://placement-report-generator.onrender.com/

## Image Upload and OCR

The application uses Pytesseract to communicate with the Tesseract OCR engine.

Supported image formats include:

- PNG
- JPEG
- WEBP
- TIFF
- BMP

Uploaded images are processed by the backend, and extracted text is returned to the application for review and editing.

The application enforces upload-size and image-dimension limits to help manage image processing.

## Document Generation

The project supports two downloadable report formats:

**PDF**
- Generated using ReportLab.
- Structured report sections.
- Formatted organisation and placement information.

**DOCX**
- Generated using python-docx.
- Editable Microsoft Word document.
- Structured placement report content.

## Limitations and Notes

- OCR accuracy depends on image quality, resolution, and text clarity.
- Extracted text should be reviewed before generating the final report.
- The application processes uploaded images and report data in memory rather than maintaining a persistent report database.
- The Render free instance may spin down after inactivity, resulting in a delay on the first subsequent visit.

## Future Enhancements

Potential improvements include:

- User authentication and role-based access.
- Persistent storage of generated reports.
- Report history and management.
- Batch document generation.
- Enhanced OCR accuracy and preprocessing.
- Additional export formats.
- Customisable report templates.
- Organisation-specific branding.

## Contributing

Contributions, suggestions, and bug reports are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Commit your changes.
5. Open a pull request.

## Author

**Chethan B.**

GitHub: https://github.com/bchethan24

## License

No open-source licence has currently been specified for this project. All rights are reserved by the project owner unless a licence is added.

---

<p align="center">
  <strong>Placement Report Generator</strong>
  <br />
  Simplifying placement report preparation through automation.
  <br /><br />
  Built with Python, FastAPI, Tesseract OCR and ReportLab.
</p>
