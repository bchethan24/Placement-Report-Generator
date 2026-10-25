from __future__ import annotations

import io
import logging
import re
import shutil
import warnings
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape

import pytesseract
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image as ReportLabImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)
from starlette.concurrency import run_in_threadpool


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("placement-report-generator")

APP_DIR = Path(__file__).resolve().parent
INDEX_FILE = APP_DIR / "index.html"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 30_000_000
SUPPORTED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "TIFF", "BMP"}

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

app = FastAPI(
    title="Placement Report Generator",
    description="Create placement reports with OCR-assisted image entry and downloadable PDF or DOCX files.",
    version="1.0.0",
)


class ReportData(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    profile: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    departments: str = Field(min_length=1, max_length=1200)
    about_organisation: str = Field(min_length=1, max_length=12000)
    job_description: str = Field(default="", max_length=18000)
    shortlisting_process: str = Field(min_length=1, max_length=12000)
    cgpa_cutoff: str = Field(min_length=1, max_length=120)
    test_required: Literal["Yes", "No"]
    gd_required: Literal["Yes", "No"]
    interview_rounds: int = Field(ge=0, le=20)
    online_assessment: str = Field(default="", max_length=6000)
    written_test_details: str = Field(default="", max_length=8000)
    interview_details: str = Field(default="", max_length=8000)
    suggestions: str = Field(default="", max_length=6000)
    compensation: str = Field(min_length=1, max_length=500)

    @field_validator(
        "company_name",
        "profile",
        "location",
        "departments",
        "about_organisation",
        "job_description",
        "shortlisting_process",
        "cgpa_cutoff",
        "online_assessment",
        "written_test_details",
        "interview_details",
        "suggestions",
        "compensation",
        mode="before",
    )
    @classmethod
    def trim_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_process_details(self) -> "ReportData":
        if self.test_required == "Yes" and not (
            self.online_assessment or self.written_test_details
        ):
            raise ValueError(
                "Add online assessment or written test details when Test is Yes."
            )
        if (
            (self.interview_rounds > 0 or self.gd_required == "Yes")
            and not self.interview_details
        ):
            raise ValueError(
                "Add interview or group discussion details for the selected process."
            )
        return self

    @model_validator(mode="after")
    def validate_total_text(self) -> "ReportData":
        total_length = sum(
            len(value)
            for value in self.model_dump().values()
            if isinstance(value, str)
        )
        if total_length > 70_000:
            raise ValueError("The combined report text is too long.")
        return self


@app.middleware("http")
async def set_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path == "/":
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    if not INDEX_FILE.is_file():
        raise HTTPException(status_code=500, detail="The application page is unavailable.")
    return FileResponse(
        INDEX_FILE,
        media_type="text/html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/favicon.svg", include_in_schema=False)
@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> FileResponse:
    return FileResponse(
        APP_DIR / "public" / "favicon.svg",
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/healthz", include_in_schema=False)
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "ocr_available": bool(shutil.which("tesseract")),
    }


def run_ocr(image_bytes: bytes) -> str:
    if not shutil.which("tesseract"):
        raise HTTPException(
            status_code=503,
            detail="The OCR engine is not available. Please try again later.",
        )
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            if source.format not in SUPPORTED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=415,
                    detail="Unsupported image format. Use PNG, JPG, WEBP, TIFF, or BMP.",
                )
            if getattr(source, "n_frames", 1) > 1:
                raise HTTPException(
                    status_code=415,
                    detail="Animated images are not supported. Upload a single image frame.",
                )
            image = ImageOps.exif_transpose(source).convert("RGB")
            text = pytesseract.image_to_string(
                image,
                lang="eng",
                config="--oem 3 --psm 6",
                timeout=45,
            )
    except HTTPException:
        raise
    except Image.DecompressionBombError as error:
        raise HTTPException(
            status_code=413,
            detail="This image has too many pixels to process safely.",
        ) from error
    except Image.DecompressionBombWarning as error:
        raise HTTPException(
            status_code=413,
            detail="This image has too many pixels to process safely.",
        ) from error
    except UnidentifiedImageError as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a readable image.",
        ) from error
    except OSError as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a readable image.",
        ) from error
    except pytesseract.TesseractNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail="The OCR engine is not available. Please try again later.",
        ) from error
    except RuntimeError as error:
        if "timeout" in str(error).lower():
            raise HTTPException(
                status_code=504,
                detail="OCR took too long. Try a smaller or clearer image.",
            ) from error
        logger.exception("OCR processing failed")
        raise HTTPException(
            status_code=500,
            detail="OCR could not process this image. Please try another file.",
        ) from error
    except Exception as error:
        logger.exception("OCR processing failed")
        raise HTTPException(
            status_code=500,
            detail="OCR could not process this image. Please try another file.",
        ) from error
    return text.strip()


def prepare_report_image(image_bytes: bytes) -> bytes:
    """Validate and normalize a single uploaded image for PDF and DOCX embedding."""
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Choose a job description image.")
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="This image is over 10 MB. Choose a smaller file.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as source:
                if source.format not in SUPPORTED_IMAGE_FORMATS:
                    raise HTTPException(
                        status_code=415,
                        detail="Unsupported image format. Use PNG, JPG, WEBP, TIFF, or BMP.",
                    )
                if getattr(source, "n_frames", 1) > 1:
                    raise HTTPException(
                        status_code=415,
                        detail="Animated images are not supported. Upload a single image frame.",
                    )
                source.load()
                image = ImageOps.exif_transpose(source)
                if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    flattened = Image.new("RGB", rgba.size, "white")
                    flattened.paste(rgba, mask=rgba.getchannel("A"))
                    image = flattened
                else:
                    image = image.convert("RGB")
                image.thumbnail((2400, 2400), Image.Resampling.LANCZOS)

                output = io.BytesIO()
                if source.format == "JPEG":
                    image.save(output, format="JPEG", quality=94, optimize=True)
                else:
                    image.save(output, format="PNG", optimize=True)
                return output.getvalue()
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise HTTPException(
            status_code=413,
            detail="This image has too many pixels to include safely.",
        ) from error
    except UnidentifiedImageError as error:
        raise HTTPException(
            status_code=415,
            detail="The uploaded file is not a readable image.",
        ) from error


async def read_job_description_image(file: UploadFile) -> bytes:
    try:
        image_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await file.close()
    return await run_in_threadpool(prepare_report_image, image_bytes)


def parse_report_form(report_json: str) -> ReportData:
    try:
        return ReportData.model_validate_json(report_json)
    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=[{"msg": item["msg"]} for item in error.errors()],
        ) from error


@app.post("/ocr")
async def extract_image_text(
    file: UploadFile = File(...),
    purpose: Literal["job-description", "test-details"] = Form(...),
) -> dict[str, str | int]:
    del purpose  # The caller determines which editable field receives the result.
    try:
        image_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await file.close()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Choose an image before uploading.")
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="This image is over 10 MB. Choose a smaller file.",
        )

    text = await run_in_threadpool(run_ocr, image_bytes)
    if not text:
        raise HTTPException(
            status_code=422,
            detail="No readable text was found. Try a clearer, higher-resolution image.",
        )
    return {
        "text": text,
        "filename": (file.filename or "image")[:255],
        "characters": len(text),
    }


def register_pdf_fonts() -> tuple[str, str]:
    regular_candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    ]
    bold_candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
    ]

    regular_path = next((path for path in regular_candidates if path.is_file()), None)
    bold_path = next((path for path in bold_candidates if path.is_file()), None)
    if regular_path and bold_path:
        pdfmetrics.registerFont(TTFont("PlacementSans", str(regular_path)))
        pdfmetrics.registerFont(TTFont("PlacementSans-Bold", str(bold_path)))
        return "PlacementSans", "PlacementSans-Bold"

    logger.warning("DejaVu/Liberation fonts not found; using ReportLab built-in fonts")
    return "Helvetica", "Helvetica-Bold"


def clean_pdf_text(value: str) -> str:
    return "".join(
        character
        for character in value
        if character in "\n\t" or ord(character) >= 32
    ).replace("\r\n", "\n").replace("\r", "\n")


HIGHLIGHTED_LABELS = {
    "Profile",
    "Location",
    "Open for Departments",
    "CGPA Cutoff",
    "TEST",
    "GD",
    "Number of Interview Rounds",
}


def get_report_sections(
    report: ReportData,
) -> list[tuple[str, list[tuple[str | None, str]]]]:
    return [
        (
            "Position details",
            [
                ("Profile", report.profile),
                ("Location", report.location),
                ("Open for Departments", report.departments),
            ],
        ),
        ("About the Organisation", [(None, report.about_organisation)]),
        ("Job Description", [(None, report.job_description)]),
        (
            "Shortlisting Process",
            [
                (None, report.shortlisting_process),
                ("CGPA Cutoff", report.cgpa_cutoff),
            ],
        ),
        (
            "Selection Process",
            [
                ("TEST", report.test_required),
                ("GD", report.gd_required),
                ("Number of Interview Rounds", str(report.interview_rounds)),
            ],
        ),
        (
            "Test & Interview Details",
            [
                ("Online assessment", report.online_assessment or "Not provided"),
                (
                    "Written test breakdown / PYQs",
                    report.written_test_details or "Not provided",
                ),
                ("Interview", report.interview_details or "Not provided"),
            ],
        ),
        ("Compensation:", [(None, report.compensation)]),
        ("Suggestions:", [(None, report.suggestions or "Not provided")]),
    ]


def build_report_pdf(
    report: ReportData,
    job_description_image: bytes | None = None,
) -> bytes:
    regular_font, bold_font = register_pdf_fonts()
    company_style = ParagraphStyle(
        "CompanyName",
        fontName=bold_font,
        fontSize=22,
        leading=28,
        textColor=colors.HexColor("#990000"),
        alignment=TA_LEFT,
        spaceAfter=15,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        fontName=bold_font,
        fontSize=18,
        leading=23,
        textColor=colors.HexColor("#FFC000"),
        alignment=TA_LEFT,
        spaceBefore=11,
        spaceAfter=7,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        fontName=regular_font,
        fontSize=16,
        leading=22,
        textColor=colors.black,
        alignment=TA_LEFT,
        spaceAfter=7,
        splitLongWords=True,
    )

    story = [
        Paragraph(escape(clean_pdf_text(report.company_name)), company_style),
        HRFlowable(
            width="100%",
            thickness=1,
            color=colors.HexColor("#E4E7DF"),
            spaceBefore=1,
            spaceAfter=8,
        ),
    ]
    for heading, entries in get_report_sections(report):
        story.append(Paragraph(escape(heading), section_style))
        if heading == "Job Description" and job_description_image:
            story.extend(
                [
                    Spacer(1, 12),
                    ReportLabImage(
                        io.BytesIO(job_description_image),
                        width=A4[0] - 1.44 * inch,
                        height=8.5 * inch,
                        kind="proportional",
                        hAlign="LEFT",
                    ),
                    Spacer(1, 8),
                ]
            )
        for label, value in entries:
            if label is None and not value.strip():
                continue
            safe_value = escape(clean_pdf_text(value)).replace("\n", "<br/>")
            if label is None:
                story.append(Paragraph(safe_value, body_style))
                continue

            safe_label = escape(clean_pdf_text(label))
            if label in HIGHLIGHTED_LABELS:
                label_markup = (
                    f'<font name="{bold_font}" color="#FFC000">'
                    f"{safe_label}:</font>"
                )
            else:
                label_markup = f"{safe_label}:"
            story.append(Paragraph(f"{label_markup} {safe_value}", body_style))
        story.append(Spacer(1, 5))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.72 * inch,
        leftMargin=0.72 * inch,
        topMargin=0.66 * inch,
        bottomMargin=0.66 * inch,
        title=f"{report.company_name} — Placement Report",
        author="Placement Report Generator",
        pageCompression=1,
    )
    document.build(story)
    return buffer.getvalue()


def build_report_docx(
    report: ReportData,
    job_description_image: bytes | None = None,
) -> bytes:
    document = Document()
    page = document.sections[0]
    page.top_margin = Inches(0.66)
    page.bottom_margin = Inches(0.66)
    page.left_margin = Inches(0.72)
    page.right_margin = Inches(0.72)

    normal_style = document.styles["Normal"]
    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(16)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)
    normal_style.paragraph_format.space_after = Pt(7)
    normal_style.paragraph_format.line_spacing = 1.375

    company = document.add_paragraph()
    company.paragraph_format.space_after = Pt(15)
    company_run = company.add_run(clean_pdf_text(report.company_name))
    company_run.font.name = "Arial"
    company_run.font.size = Pt(22)
    company_run.font.bold = True
    company_run.font.color.rgb = RGBColor(0x99, 0, 0)

    for heading, entries in get_report_sections(report):
        section_heading = document.add_paragraph()
        section_heading.paragraph_format.space_before = Pt(11)
        section_heading.paragraph_format.space_after = Pt(7)
        section_heading.paragraph_format.keep_with_next = True
        heading_run = section_heading.add_run(clean_pdf_text(heading))
        heading_run.font.name = "Arial"
        heading_run.font.size = Pt(18)
        heading_run.font.bold = True
        heading_run.font.color.rgb = RGBColor(0xFF, 0xC0, 0)

        if heading == "Job Description" and job_description_image:
            with Image.open(io.BytesIO(job_description_image)) as source:
                image_width, image_height = source.size
            maximum_width_inches = 6.82
            maximum_height_inches = 8.5
            fitted_width_inches = min(
                maximum_width_inches,
                maximum_height_inches * image_width / image_height,
            )
            image_paragraph = document.add_paragraph()
            image_paragraph.paragraph_format.space_before = Pt(10)
            image_paragraph.paragraph_format.space_after = Pt(10)
            image_paragraph.add_run().add_picture(
                io.BytesIO(job_description_image),
                width=Inches(fitted_width_inches),
            )

        for label, value in entries:
            if label is None and not value.strip():
                continue
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_after = Pt(7)

            if label is not None:
                label_run = paragraph.add_run(f"{clean_pdf_text(label)}:")
                label_run.font.name = "Arial"
                label_run.font.size = Pt(16)
                if label in HIGHLIGHTED_LABELS:
                    label_run.font.bold = True
                    label_run.font.color.rgb = RGBColor(0xFF, 0xC0, 0)
                paragraph.add_run(" ")

            for index, line in enumerate(clean_pdf_text(value).split("\n")):
                if index:
                    paragraph.add_run().add_break()
                body_run = paragraph.add_run(line)
                body_run.font.name = "Arial"
                body_run.font.size = Pt(16)
                body_run.font.color.rgb = RGBColor(0, 0, 0)

    document.core_properties.title = f"{report.company_name} - Placement Report"
    document.core_properties.author = "Placement Report Generator"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def get_report_filename(report: ReportData, extension: str) -> str:
    company_slug = re.sub(r"[^A-Za-z0-9]+", "-", report.company_name).strip("-")
    company_slug = (company_slug[:60] or "company").lower()
    return f"{company_slug}-placement-report.{extension}"


def create_streaming_report(
    report: ReportData,
    content: bytes,
    extension: Literal["pdf", "docx"],
) -> StreamingResponse:
    media_type = (
        "application/pdf"
        if extension == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    def stream_content():
        view = memoryview(content)
        for offset in range(0, len(view), 64 * 1024):
            yield bytes(view[offset : offset + 64 * 1024])

    return StreamingResponse(
        stream_content(),
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{get_report_filename(report, extension)}"',
            "Content-Length": str(len(content)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def create_pdf_response(
    report: ReportData,
    job_description_image: bytes | None = None,
) -> StreamingResponse:
    if not report.job_description.strip() and job_description_image is None:
        raise HTTPException(
            status_code=422,
            detail="Enter job description text or attach a job description image.",
        )
    try:
        pdf_bytes = await run_in_threadpool(
            build_report_pdf,
            report,
            job_description_image,
        )
    except Exception as error:
        logger.exception("PDF generation failed")
        raise HTTPException(
            status_code=500,
            detail="The PDF could not be generated. Check the report details and try again.",
        ) from error
    return create_streaming_report(report, pdf_bytes, "pdf")


@app.post("/reports/pdf")
async def generate_pdf(report: ReportData) -> StreamingResponse:
    return await create_pdf_response(report)


@app.post("/reports/pdf-with-image")
async def generate_pdf_with_image(
    report_json: str = Form(...),
    job_description_image: UploadFile = File(...),
) -> StreamingResponse:
    report = parse_report_form(report_json)
    image_bytes = await read_job_description_image(job_description_image)
    return await create_pdf_response(report, image_bytes)


async def create_docx_response(
    report: ReportData,
    job_description_image: bytes | None = None,
) -> StreamingResponse:
    if not report.job_description.strip() and job_description_image is None:
        raise HTTPException(
            status_code=422,
            detail="Enter job description text or attach a job description image.",
        )
    try:
        docx_bytes = await run_in_threadpool(
            build_report_docx,
            report,
            job_description_image,
        )
    except Exception as error:
        logger.exception("DOCX generation failed")
        raise HTTPException(
            status_code=500,
            detail="The DOCX could not be generated. Check the report details and try again.",
        ) from error
    return create_streaming_report(report, docx_bytes, "docx")


@app.post("/reports/docx")
async def generate_docx(report: ReportData) -> StreamingResponse:
    return await create_docx_response(report)


@app.post("/reports/docx-with-image")
async def generate_docx_with_image(
    report_json: str = Form(...),
    job_description_image: UploadFile = File(...),
) -> StreamingResponse:
    report = parse_report_form(report_json)
    image_bytes = await read_job_description_image(job_description_image)
    return await create_docx_response(report, image_bytes)
