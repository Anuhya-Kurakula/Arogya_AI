import os
from functools import lru_cache
from langchain_community.vectorstores import FAISS
from src.embeddings import get_embeddings
from src.loader import load_documents
from src.splitter import split_documents


def create_vector_db(chunks):

    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(
        chunks,
        embeddings
    )

    vectorstore.save_local("vectorstore/faiss_index")
    load_vector_db.cache_clear()


@lru_cache(maxsize=1)
def load_vector_db():
    index_path = "vectorstore/faiss_index"
    if not os.path.exists(index_path):
        docs = load_documents()
        if docs:
            chunks = split_documents(docs)
            create_vector_db(chunks)

    embeddings = get_embeddings()

    return FAISS.load_local(
        index_path,
        embeddings,
        allow_dangerous_deserialization=True
    )