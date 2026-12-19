import json
import re
import urllib.error
import urllib.request
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

MRDU_CHAT_URL = "http://127.0.0.1:8001/api/chat"

app = FastAPI(title="CampusVoice API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class VoiceTurn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str = Field(pattern="^(en-IN|te-IN)$")

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "CampusVoice"}

def is_greeting(text: str) -> bool:
    """Return True for simple greetings."""
    q = text.strip().lower().rstrip("?.!,")
    return bool(re.match(r"^(hello|hi|hey|good\s+morning|good\s+afternoon|good\s+evening)$", q))


def is_ambiguous_course_question(text: str) -> bool:
    """Return True for short/incomplete course questions lacking program/university context."""
    q = text.strip().lower().rstrip("?.!")
    ambiguous_patterns = [
        r"^(what\s+(are\s+(the\s+)?)?)?courses$",
        r"^(what\s+are\s+the\s+)?available\s+courses$",
        r"^(tell\s+me\s+about\s+)?(the\s+)?courses$",
    ]
    return any(re.match(p, q) for p in ambiguous_patterns)


def normalize_spoken_query(text: str) -> str:
    """Normalize likely speech-to-text mistakes for MRDU course/program/location queries."""
    normalized = text.strip()
    # Telugu / Telugu-transliterated Tirupati campus location questions
    if "తిరుపతి" in normalized and any(kw in normalized for kw in ("క్యాంపస్", "లొకేటెడ్", "ఎక్కడ", "అడ్రస్")):
        return "Where is the Tirupati campus located?"
    # Telugu / Telugu-English mixed course questions
    if any(kw in normalized for kw in ("కోర్సెస్", "కోర్సులు")):
        if "తిరుపతి" in normalized:
            return "What B.Tech and M.Tech courses are offered at MRDU Tirupati campus?"
        if "బీటెక్" in normalized or re.search(r"\bb\.?\s*tech\b|\bbtech\b", normalized, flags=re.IGNORECASE):
            return "What B.Tech courses does MRDU offer?"
        return "What B.Tech and M.Tech courses does MRDU offer?"
    if re.search(r"\bcauses\s+(?:colleges?\s+offering|offered|offering|available|mrdu)\b", normalized, flags=re.IGNORECASE):
        normalized = re.sub(r"\bcauses\b", "courses", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bb\s*\.?\s*tec\b|\bb\s+tech\b", "B.Tech", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bcomputer\s+science\s+engineering\b", "Computer Science and Engineering", normalized, flags=re.IGNORECASE)
    if re.search(r"\b(?:does\s+the\s+|are\s+the\s+)?colleges?\s+offering\s+for\s+B\.Tech\s+students\b", normalized, flags=re.IGNORECASE):
        return "What B.Tech courses does MRDU offer?"
    if re.search(r"\bcourses\b.*\b(?:college|colleges)\b.*\boffering\b", normalized, flags=re.IGNORECASE):
        return "What B.Tech and M.Tech courses does MRDU offer?"
    normalized = re.sub(r"\b(?:the\s+)?college\s+(address|located|location)\b", r"MRDU \1", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bcolleges?\s+offering\b", "MRDU offering", normalized, flags=re.IGNORECASE)
    return normalized


@app.post("/api/voice-turn")
def voice_turn(payload: VoiceTurn):
    if is_greeting(payload.text):
        reply = (
            "నమస్కారం! నేను CampusVoice, మీ MRDU కళాశాల హెల్ప్‌డెస్క్ అసిస్టెంట్. మీరు కోర్సులు, అడ్మిషన్లు, క్యాంపస్‌లు, ఫీజులు మరియు అకడమిక్ సమాచారం గురించి తెలుగు లేదా ఇంగ్లీష్‌లో అడగవచ్చు."
            if payload.language == "te-IN"
            else "Hello! I'm CampusVoice, your MRDU college helpdesk assistant. You can ask me about courses, admissions, campuses, fees, and academic information in English or Telugu."
        )
        return {
            "reply": reply,
            "language": payload.language,
            "mode": "greeting",
            "grounded": False,
            "sources": [],
        }

    if is_ambiguous_course_question(payload.text):
        reply = (
            "మీరు MRDU B.Tech లేదా M.Tech కోర్సుల గురించి అడుగుతున్నారా?"
            if payload.language == "te-IN"
            else "Are you asking about MRDU B.Tech or M.Tech courses?"
        )
        return {
            "reply": reply,
            "language": payload.language,
            "mode": "mrdu-rag-clarify",
            "grounded": False,
            "sources": [],
        }

    cleaned = normalize_spoken_query(payload.text)
    asks_fees = bool(re.search(r"\b(fee|fees|tuition)\b", cleaned, flags=re.IGNORECASE))
    asks_courses = bool(re.search(r"\b(course|courses|program|programs|branch|branches)\b", cleaned, flags=re.IGNORECASE))
    mrdu_question = (
        ("What courses are offered for B.Tech?" if re.search(r"\bb\.?\s*tech\b", cleaned, flags=re.IGNORECASE) else "What courses does MRDU offer?")
        if (asks_fees and asks_courses)
        else cleaned
    )
    if payload.language == "te-IN":
        mrdu_question = f"{mrdu_question} Please answer in natural Telugu while keeping course names, campus names, and technical terms accurate."
    req_body = json.dumps({"question": mrdu_question}).encode("utf-8")
    req = urllib.request.Request(
        MRDU_CHAT_URL,
        data=req_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        answer = data.get("answer", "").strip()
        sources = data.get("sources") or []
        if asks_courses and re.search(r"\b(MBA|MCA|BBA|BCA|Ph\.?D\.?)\b", answer, flags=re.IGNORECASE):
            filtered_lines = [
                line for line in answer.splitlines()
                if not re.search(r"\b(MBA|MCA|BBA|BCA|Ph\.?D\.?)\b", line, flags=re.IGNORECASE)
            ]
            answer = "\n".join(filtered_lines).strip()
        if asks_fees:
            source_names = ", ".join(s.get("title", "") for s in sources if s.get("title"))
            source_note = f" Checked sources: {source_names}." if source_names else ""
            fee_note = (
                "Official tuition fees are unavailable in the current MRDU knowledge base sources."
                f"{source_note} Only supplementary/exam fee or general admission details are present, so exact tuition fees cannot be provided."
            )
            if asks_courses:
                course_section = answer if sources else "Course information could not be verified from the available MRDU sources."
                answer = f"B.Tech Courses:\n{course_section}\n\nAcademic Fees:\n{fee_note}"
            elif "supplementary" in answer.lower() or "could not verify" in answer.lower() or "couldn't find enough information" in answer.lower() or "not" in answer.lower():
                answer = fee_note
        elif not sources and "couldn't find enough information" in answer.lower():
            if payload.language == "te-IN":
                answer = f"{answer} దయచేసి మీ ప్రశ్నను మరో విధంగా లేదా మరింత స్పష్టంగా అడగండి (ఉదాహరణకు: MRDU B.Tech లేదా M.Tech కోర్సులు)."
            else:
                answer = f"{answer} Could you please rephrase or clarify your question—for example, ask about MRDU B.Tech, M.Tech, admissions, or courses?"
        return {
            "reply": answer,
            "language": payload.language,
            "mode": "mrdu-rag",
            "grounded": bool(sources),
            "sources": sources,
        }
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        if payload.language == "te-IN":
            reply = "క్షమించండి, MRDU నాలెడ్జ్ బేస్ సేవ ప్రస్తుతం అందుబాటులో లేదు. దయచేసి కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి."
        else:
            reply = "Sorry, the MRDU knowledge base service is currently unavailable. Please try again shortly."
        return {
            "reply": reply,
            "language": payload.language,
            "mode": "mrdu-rag-unavailable",
            "grounded": False,
            "sources": [],
        }
