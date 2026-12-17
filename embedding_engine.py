from fastembed import TextEmbedding

model = TextEmbedding(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    threads=1
)


def generate_embeddings(texts):
    if isinstance(texts, str):
        texts = [texts]

    return [
        embedding.tolist()
        for embedding in model.embed(texts)
    ]


def generate_embedding(text):
    return generate_embeddings([text])[0]