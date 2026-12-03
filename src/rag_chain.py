import re

from src.retriever import get_retriever
from tools.medical_tools import check_medical_tools

_STOPWORDS = {
    "what", "are", "is", "the", "a", "an", "of", "for", "to", "in", "on",
    "and", "or", "how", "why", "when", "where", "which", "who", "do", "does",
    "can", "could", "should", "would", "with", "about", "from", "by", "at",
}


def _extract_relevant_sentences(question, docs, max_sentences=3):
    """Return the most relevant sentences from retrieved docs based on keyword overlap."""
    keywords = {
        w for w in re.findall(r"\w+", question.lower())
        if len(w) > 2 and w not in _STOPWORDS
    }

    scored = []
    seen = set()
    for doc_idx, doc in enumerate(docs):
        text = re.sub(r"\s+", " ", doc.page_content).strip()
        sentences = re.split(r"(?<=[.!?])\s+", text)

        for sent in sentences:
            sent = sent.strip()
            if len(sent) < 20 or sent.endswith("?") or sent in seen:
                continue
            if sum(c.isdigit() for c in sent) > len(sent) * 0.3:
                continue
            seen.add(sent)
            words = set(re.findall(r"\w+", sent.lower()))
            overlap = len(keywords & words)
            scored.append((overlap, -doc_idx, sent))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    if keywords:
        scored = [item for item in scored if item[0] > 0]
    top = scored[:max_sentences]
    if not top:
        return ""

    return "\n".join(f"- {item[2]}" for item in top)


def ask_question(question):

    # Medical tools first (e.g., BMI calculator, dosage, etc.)
    try:
        tool_response = check_medical_tools(question)
        if tool_response:
            return f"⚕ Medical Tool\n\n{tool_response}"

    except Exception as e:
        print("Tool Error:", e)

    # WHO PDFs (pure extractive document retrieval, no LLM/API key required)
    try:
        retriever = get_retriever()
        docs = retriever.invoke(question)

        if docs:
            answer = _extract_relevant_sentences(question, docs, max_sentences=3)
            if answer:
                return answer

    except Exception as e:
        print("RAG Error:", e)

    return "📄 No matching information found in the indexed documents. Please upload and index WHO PDF documents in the sidebar first."
