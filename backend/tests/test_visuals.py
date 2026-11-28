import io

from PIL import Image
from reportlab.pdfgen import canvas

from app.services.visuals import prepare_image, render_document_pages


def test_prepare_image_downscales_and_normalizes_format():
    source = io.BytesIO()
    Image.new("RGB", (1200, 600), "#336699").save(source, format="PNG")

    data, content_type = prepare_image(
        source.getvalue(),
        max_dimension=256,
        jpeg_quality=82,
    )

    assert content_type == "image/jpeg"
    with Image.open(io.BytesIO(data)) as prepared:
        assert prepared.size == (256, 128)
        assert prepared.format == "JPEG"


def test_render_image_only_pdf_as_visual_pages():
    pdf_buffer = io.BytesIO()
    pdf = canvas.Canvas(pdf_buffer, pagesize=(300, 200))
    for color in ("#336699", "#993366"):
        pdf.setFillColor(color)
        pdf.rect(0, 0, 300, 200, fill=1, stroke=0)
        pdf.showPage()
    pdf.save()

    pages = render_document_pages(
        pdf_buffer.getvalue(),
        ".pdf",
        max_pages=1,
        dpi=72,
    )

    assert len(pages) == 1
    data, content_type = pages[0]
    assert content_type == "image/jpeg"
    with Image.open(io.BytesIO(data)) as page:
        assert page.format == "JPEG"
        assert page.size == (300, 200)
