# Placement Report Generator

A FastAPI app for creating placement reports from role details, extracting text from uploaded images, and downloading styled PDFs.

## Run & Operate

- `pnpm --filter @workspace/placement-report-generator run dev` — run the FastAPI web app
- `pnpm --filter @workspace/placement-report-generator run build` — sync Python dependencies for production
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from the OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- Python packages are listed in `requirements.txt` and `pyproject.toml`; the runtime also requires the Nix `tesseract` binary.

## Stack

- pnpm workspaces, Node.js 24, TypeScript 5.9, Python 3.11
- Web app: FastAPI + Uvicorn; a single HTML/CSS/JS page is served directly by FastAPI
- OCR: pytesseract + Pillow + system Tesseract
- PDF generation: ReportLab
- Shared API artifact: Express 5
- DB: PostgreSQL + Drizzle ORM
- Validation: Zod (`zod/v4`), `drizzle-zod`
- API codegen: Orval (from OpenAPI spec)
- Build: esbuild (CJS bundle)

## Where things live

- `artifacts/placement-report-generator/app.py` — OCR, input validation, PDF creation, and FastAPI routes
- `artifacts/placement-report-generator/index.html` — responsive form and browser-side validation/download flow
- `requirements.txt` — Python runtime dependencies

## Architecture decisions

- Uploaded images and report form values are processed in memory; reports are not persisted.
- OCR detail images populate the written-test details field so users can review and edit the result.

## Product

- Builds placement reports with organisation, role, shortlist, test, interview, compensation, and candidate-suggestion details.
- Runs OCR on job-description and test images, then fills editable text fields.
- Streams PDFs using the requested company, section-heading, and body typography colors and sizes.

## User preferences

- Keep the PDF company title at #990000 / 22pt bold, section titles at #FFC000 / 18pt bold, and data/body text at #000000 / 16pt regular.

## Gotchas

- The FastAPI workflow must use the Python environment from the workspace root; artifact production runs Uvicorn rather than serving a static Vite build.

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details
