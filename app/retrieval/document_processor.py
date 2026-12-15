
from pathlib import Path
import hashlib
from typing import Any
from uuid import uuid4

from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.retrieval.document_retriever import DocumentRetriever
from app.core.document_catalog import retired


class DocumentProcessor:
    """Extract, chunk, and index uploaded documents."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

    def __init__(self, retriever: DocumentRetriever | None = None):
        self.retriever = retriever or DocumentRetriever()

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=150,
            length_function=len,
        )

    def extract_text(self, file_path: str | Path) -> str:
        path = Path(file_path)
        extension = path.suffix.lower()

        if extension not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type: {extension}"
            )

        if extension == ".txt":
            text = path.read_text(encoding="utf-8-sig")

        elif extension == ".pdf":
            reader = PdfReader(str(path))
            text = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

        else:
            document = Document(str(path))
            text = "\n".join(
                paragraph.text
                for paragraph in document.paragraphs
            )

        if not text.strip():
            raise ValueError(
                "No readable text found in the document."
            )

        return text.strip()

    def process_file(
        self,
        file_path: str | Path,
        original_name: str | None = None,
    ) -> dict[str, Any]:
        path = Path(file_path)

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.retriever._load_if_available()
        inactive = retired()
        for meta in self.retriever.vector_store.metadatas:
            if meta.get("sha256") == digest and meta.get("document_id") not in inactive:
                return {"document_id": meta["document_id"], "file_name": meta["file_name"], "chunks_created": 0, "status": "duplicate"}
        pages = [(i, p.extract_text() or "") for i,p in enumerate(PdfReader(str(path)).pages, 1)] if path.suffix.lower() == ".pdf" else [(None, self.extract_text(path))]
        chunks = [(page, chunk) for page, text in pages for chunk in self.splitter.split_text(text)]
        if not chunks:
            raise ValueError("No readable text found in the document.")

        document_id = str(uuid4())

        documents = [
            {
                "text": chunk,
                "page": page,
                "sha256": digest,
                "document_id": document_id,
                "file_name": original_name or path.name,
                "file_type": path.suffix.lower(),
                "chunk_index": index,
            }
            for index, (page, chunk) in enumerate(chunks)
        ]

        ids = self.retriever.add_documents(documents)

        self.retriever.save()

        return {
            "document_id": document_id,
            "file_name": original_name or path.name,
            "chunks_created": len(ids),
            "status": "indexed",
        }
