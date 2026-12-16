
from io import BytesIO
from pypdf import PdfReader
from docx import Document


def extract_text(content: bytes, filename: str):
    filename = filename.lower()

    if filename.endswith(".pdf"):
        reader = PdfReader(BytesIO(content))
        return "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif filename.endswith(".docx"):
        document = Document(BytesIO(content))
        return "\n".join(
            p.text for p in document.paragraphs
        )

    elif filename.endswith(".txt"):
        return content.decode("utf-8")

    else:
        raise ValueError("Unsupported file format")
