
def chunk_text(text, chunk_size=150, overlap=30):
    if not 0 <= overlap < chunk_size:
        raise ValueError("Invalid overlap")

    words = text.split()
    chunks = []
    step = chunk_size - overlap

    for i in range(0, len(words), step):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk)

        if i + chunk_size >= len(words):
            break

    return chunks
