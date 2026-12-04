import fitz


def extract_resume_text(file_path: str) -> str:
    extracted_text = []

    with fitz.open(file_path) as pdf:
        for page in pdf:
            text = page.get_text()
            extracted_text.append(text)

    return "\n".join(extracted_text).strip()