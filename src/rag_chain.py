import re

from deep_translator import GoogleTranslator, MyMemoryTranslator

from src.retriever import get_retriever
from tools.medical_tools import check_medical_tools

_STOPWORDS = {
    "what", "are", "is", "the", "a", "an", "of", "for", "to", "in", "on",
    "and", "or", "how", "why", "when", "where", "which", "who", "do", "does",
    "can", "could", "should", "would", "with", "about", "from", "by", "at",
}


def _detect_language(text):
    """Detect common Indian/non-ASCII script language codes, defaulting to 'en'."""
    if re.search(r"[\u0c00-\u0c7f]", text):
        return "te"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    if re.search(r"[^\x00-\x7f]", text):
        return "auto"
    return "en"


_MYMEMORY_LANG_MAP = {
    "en": "en-GB",
    "te": "te-IN",
    "hi": "hi-IN",
}


def _translate(text, source, target):
    """Translate text without an API key; falls back to MyMemoryTranslator on rate limit."""
    try:
        res = GoogleTranslator(source=source, target=target).translate(text)
        if res:
            return res
    except Exception as e:
        print("GoogleTranslator Error:", e)
    try:
        src = _MYMEMORY_LANG_MAP.get(source, source)
        tgt = _MYMEMORY_LANG_MAP.get(target, target)
        res = MyMemoryTranslator(source=src, target=tgt).translate(text[:450])
        if res:
            return res
    except Exception as e:
        print("MyMemoryTranslator Error:", e)
    return text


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
    lang = _detect_language(question)
    en_question = _translate(question, lang, "en") if lang != "en" else question

    # Medical tools first (e.g., BMI calculator, dosage, etc.)
    try:
        tool_response = check_medical_tools(en_question)
        if tool_response:
            result = f"⚕ Medical Tool\n\n{tool_response}"
            if lang not in ("en", "auto"):
                return _translate(result, "en", lang)
            return result

    except Exception as e:
        print("Tool Error:", e)

    # WHO PDFs (pure extractive document retrieval, no LLM/API key required)
    try:
        retriever = get_retriever()
        docs = retriever.invoke(en_question)

        if docs:
            answer = _extract_relevant_sentences(en_question, docs, max_sentences=3)
            if answer:
                if lang not in ("en", "auto"):
                    return _translate(answer, "en", lang)
                return answer

    except Exception as e:
        print("RAG Error:", e)

    not_found = "📄 No matching information found in the indexed documents. Please upload and index WHO PDF documents in the sidebar first."
    if lang not in ("en", "auto"):
        return _translate(not_found, "en", lang)
    return not_found
