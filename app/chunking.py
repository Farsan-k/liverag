
from langchain_text_splitters import RecursiveCharacterTextSplitter


def create_text_chunks(text, document_id):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        add_start_index=False,
    )

    chunks = text_splitter.split_text(text)

    chunk_list = []

    for chunk_index, chunk_text in enumerate(chunks):
        chunk_list.append({
            "document_id": document_id,
            "chunk_index": chunk_index,
            "text": chunk_text,
        })

    return chunk_list


def create_pdf_page_chunks(pages, document_id):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        add_start_index=False,
    )

    chunk_list = []
    chunk_index = 0

    for page in pages:
        page_number = page["page_number"]
        page_text = page["text"].strip()

        if not page_text:
            continue

        chunks = text_splitter.split_text(page_text)

        for chunk_text in chunks:
            chunk_list.append({
                "document_id": document_id,
                "chunk_index": chunk_index,
                "page_number": page_number,
                "text": chunk_text,
            })

            chunk_index += 1

    return chunk_list
