from datetime import datetime
import json
import os
import re
from typing import List, Literal, Optional
from uuid import UUID

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from analysis_models import AnalysisRecord
from auth import get_current_user
from auth_models import User
from auth_utils import decode_access_token
from database import get_db

load_dotenv()

GEMINI_MODEL = "gemini-3.8-flash"

router = APIRouter(prefix="/analysis", tags=["Scam Analysis"])


class AnalysisRequest(BaseModel):
    text: str = Field(min_length=10, max_length=5000)
    channel: Optional[str] = Field(default=None, max_length=50)
    sender_number: Optional[str] = Field(default=None, max_length=30)
    suspicious_url: Optional[str] = Field(default=None, max_length=500)


class AnalysisHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    text: str
    channel: Optional[str] = None
    risk_score: int
    risk_level: str
    category: str
    created_at: datetime


class _IndicatorItem(BaseModel):
    label: str
    points: int = Field(ge=0, le=100)


class _GeminiScamOutput(BaseModel):
    risk_score: int = Field(ge=0, le=100)
    risk_level: Literal["High", "Medium", "Low"]
    category: Literal[
        "Mobile banking scam",
        "Prize or lottery scam",
        "Job offer scam",
        "Phishing link",
        "Impersonation scam",
        "No clear scam pattern",
    ]
    indicators: List[_IndicatorItem]
    explanation: str


# A job word must be present for job-fee rules to count
JOB_WORDS = [r"\bjob\b", r"\bhiring\b", r"\bvacancy\b", r"চাকরি", r"চাকুরি", r"নিয়োগ"]

# Each rule has: what we look for, points to add, and which scam type it points to.
RULES = [
    {
        "label": "Asks for your OTP or PIN",
        "points": 35,
        "category": "Mobile banking scam",
        "patterns": [r"\botp\b", r"\bpin\b", r"ওটিপি", r"পিন"],
    },
    {
        "label": "Asks you to send money or cash out",
        "points": 30,
        "category": "Mobile banking scam",
        "patterns": [r"\bsend\b.{0,25}\b(money|taka|tk)\b", r"\bcash ?out\b", r"টাকা পাঠান"],
    },
    {
        "label": "Prize, lottery or winner claim",
        "points": 30,
        "category": "Prize or lottery scam",
        "patterns": [r"\blottery\b", r"\bwinner\b", r"\byou (have )?won\b", r"\bprize\b", r"লটারি", r"পুরস্কার"],
    },
    {
        "label": "Job offer asking for a fee or advance payment",
        "points": 30,
        "category": "Job offer scam",
        "requires": JOB_WORDS,
        "patterns": [
            r"registration fee", r"advance (payment|money)", r"security deposit",
            r"রেজিস্ট্রেশন ফি", r"অগ্রিম", r"অ্যাডভান্স", r"জামানত",
        ],
    },
    {
        "label": "Job offer with unrealistic earnings",
        "points": 25,
        "category": "Job offer scam",
        "patterns": [
            r"\bearn\s*\d+", r"ঘরে বসে\s*(আয়|ইনকাম)", r"দৈনিক\s*\d+\s*টাকা",
        ],
    },
    {
        "label": "Shortened link",
        "points": 25,
        "category": "Phishing link",
        "patterns": [r"bit\.ly", r"tinyurl", r"cutt\.ly", r"t\.co/"],
    },
    {
        "label": "Contains a web link",
        "points": 10,
        "category": "Phishing link",
        "patterns": [r"https?://"],
    },
    {
        "label": "Claims to be customer care, officer or police",
        "points": 20,
        "category": "Impersonation scam",
        "patterns": [r"customer (care|service)", r"\bhelpline\b", r"\bofficer\b", r"\bpolice\b"],
    },
    {
        "label": "Pressure or urgency",
        "points": 20,
        "category": None,
        "patterns": [r"\burgent(ly)?\b", r"\bimmediately\b", r"account.{0,20}(blocked|suspended|closed)", r"জরুরি"],
    },
]

NEXT_STEPS = {
    "High": [
        "Do not reply, click any link, or send money.",
        "Never share your OTP or PIN with anyone.",
        "Block the sender and save screenshots as evidence.",
        "If you already shared something, call your bKash, Nagad or bank official helpline now.",
        "Submit a scam report on Fraud Lens BD.",
    ],
    "Medium": [
        "Do not click links or share personal details yet.",
        "Check with the real company using its official number or app.",
        "Ask a family member or friend before you act.",
    ],
    "Low": [
        "No strong warning signs found, but stay careful.",
        "Never share your OTP or PIN.",
        "If something feels wrong, verify with the official source.",
    ],
}


def rule_matches(rule, text):
    found = any(re.search(p, text, re.IGNORECASE) for p in rule["patterns"])
    needs = rule.get("requires")
    if found and needs:
        found = any(re.search(p, text, re.IGNORECASE) for p in needs)
    return found


def analyze_text(
    text: str,
    channel: Optional[str] = None,
    sender_number: Optional[str] = None,
    suspicious_url: Optional[str] = None,
) -> dict:
    matched = [rule for rule in RULES if rule_matches(rule, text)]
    score = min(sum(rule["points"] for rule in matched), 100)

    extra_indicators = []
    category_points = {}

    if suspicious_url and suspicious_url.strip():
        url = suspicious_url.strip()
        if re.search(r"(bit\.ly|tinyurl|cutt\.ly|t\.co/)", url, re.IGNORECASE):
            extra_indicators.append({"label": "Shortened link", "points": 25})
            category_points["Phishing link"] = category_points.get("Phishing link", 0) + 25
        elif re.search(r"https?://", url, re.IGNORECASE):
            extra_indicators.append({"label": "Contains a web link", "points": 10})
            category_points["Phishing link"] = category_points.get("Phishing link", 0) + 10

        if re.search(r"(bkash|nagad|rocket)", url, re.IGNORECASE) and not re.search(
            r"\b(bkash\.com|nagad\.com\.bd|dutchbanglabank\.com)\b", url, re.IGNORECASE
        ):
            extra_indicators.append(
                {"label": "Lookalike link pretending to be a known service", "points": 30}
            )
            category_points["Phishing link"] = category_points.get("Phishing link", 0) + 30

    if sender_number and sender_number.strip():
        cleaned_num = re.sub(r"[\s\-()]", "", sender_number.strip())
        official_claim = re.search(
            r"(bkash|nagad|rocket|bank|customer (care|service)|helpline|officer|police)",
            text,
            re.IGNORECASE,
        )
        if re.match(r"^(\+?88)?01[3-9]\d{8}$", cleaned_num) and official_claim:
            extra_indicators.append(
                {
                    "label": "Personal mobile number claiming to be an official service",
                    "points": 25,
                }
            )
            category_points["Impersonation scam"] = (
                category_points.get("Impersonation scam", 0) + 25
            )

    if channel and channel.strip().lower() in {"phone call", "call"}:
        if re.search(r"(\botp\b|\bpin\b|ওটিপি|পিন|police|officer)", text, re.IGNORECASE):
            extra_indicators.append(
                {
                    "label": "High-pressure or sensitive request over a phone call",
                    "points": 15,
                }
            )

    extra_points = sum(item["points"] for item in extra_indicators)
    score = min(score + extra_points, 100)

    if score >= 60:
        level = "High"
    elif score >= 30:
        level = "Medium"
    else:
        level = "Low"

    # Scam type = the category with the most points
    for rule in matched:
        if rule["category"]:
            category_points[rule["category"]] = (
                category_points.get(rule["category"], 0) + rule["points"]
            )
    if category_points:
        category = max(category_points, key=category_points.get)
    else:
        category = "No clear scam pattern"

    indicators = [{"label": r["label"], "points": r["points"]} for r in matched] + extra_indicators

    if indicators:
        explanation = f"We found {len(indicators)} warning sign(s) in this message."
    else:
        explanation = "We did not find known warning signs in this message."

    return {
        "risk_score": score,
        "risk_level": level,
        "category": category,
        "indicators": indicators,
        "explanation": explanation,
        "next_steps": NEXT_STEPS[level],
        "method": "rule-based prototype (not AI yet)",
    }


def _analyze_with_gemini(
    text: str,
    channel: Optional[str] = None,
    sender_number: Optional[str] = None,
    suspicious_url: Optional[str] = None,
) -> Optional[dict]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not api_key.strip():
        return None

    prompt = (
        "You are a fraud and scam risk analyst for Bangladesh (supporting English and Bangla messages, "
        "mobile banking like bKash/Nagad/Rocket, job/lottery scams, phishing links, and impersonation).\n"
        "Analyze the input below and return a structured scam assessment.\n\n"
        "Scoring guidelines:\n"
        "- 60-100 (High): Requests for mobile banking PIN/OTP (bKash, Nagad, Rocket), "
        "upfront registration/processing fees for prizes or jobs, urgent account suspension threats, "
        "or suspicious phishing links (score 80+ for clear credential or money theft attempts).\n"
        "- 30-59 (Medium): Unsolicited offers, vague urgency, or unverified sender claims without direct credential or money requests.\n"
        "- 0-29 (Low): Normal everyday conversation with no scam indicators.\n\n"
        f"Message text:\n{text}\n"
        f"Channel: {channel or 'unknown'}\n"
        f"Sender number: {sender_number or 'none'}\n"
        f"Suspicious URL: {suspicious_url or 'none'}\n"
    )
    
    client = genai.Client(api_key=api_key.strip())
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiScamOutput,
                temperature=0.2,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            return None

        parsed = _GeminiScamOutput.model_validate(json.loads(raw_text))
        score = max(0, min(int(parsed.risk_score), 100))
        level = parsed.risk_level

        return {
            "risk_score": score,
            "risk_level": level,
            "category": parsed.category.strip() or "General scam risk",
            "indicators": [
                {"label": item.label, "points": item.points} for item in parsed.indicators
            ],
            "explanation": parsed.explanation.strip(),
            "next_steps": NEXT_STEPS[level],
            "method": f"gemini ({GEMINI_MODEL})",
        }
    except Exception:
        return None
    finally:
        close_fn = getattr(client, "close", None)
        if callable(close_fn):
            try:
                close_fn()
            except Exception:
                pass


def analyze_message(
    text: str,
    channel: Optional[str] = None,
    sender_number: Optional[str] = None,
    suspicious_url: Optional[str] = None,
) -> dict:
    ai_result = _analyze_with_gemini(
        text=text,
        channel=channel,
        sender_number=sender_number,
        suspicious_url=suspicious_url,
    )
    if ai_result is not None:
        return ai_result

    fallback = analyze_text(
        text=text,
        channel=channel,
        sender_number=sender_number,
        suspicious_url=suspicious_url,
    )
    fallback["method"] = "rule-based fallback"
    return fallback

MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_AUDIO_MIME_TYPES = {
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/ogg",
    "audio/opus",
    "audio/wav",
    "audio/x-wav",
    "audio/webm",
    "audio/flac",
}


def _analyze_audio_with_gemini(
    audio_bytes: bytes,
    mime_type: str,
    channel: Optional[str] = None,
    sender_number: Optional[str] = None,
) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not api_key.strip():
        raise RuntimeError("GEMINI_API_KEY is not configured")

    prompt = (
        "You are a fraud and scam risk analyst for Bangladesh (supporting English and Bangla speech, "
        "mobile banking scams like bKash/Nagad/Rocket, job/lottery scams, and impersonation).\n"
        "Listen to the audio clip, transcribe or summarize the relevant spoken claims in your explanation, "
        "and return a structured scam assessment.\n\n"
        "Scoring guidelines:\n"
        "- 60-100 (High): Requests for mobile banking PIN/OTP (bKash, Nagad, Rocket), "
        "upfront registration/processing fees for prizes or jobs, urgent account suspension threats, "
        "or impersonation of bank/helpline/police/officials.\n"
        "- 30-59 (Medium): Unsolicited offers, vague urgency, or unverified caller claims without direct credential or money requests.\n"
        "- 0-29 (Low): Normal everyday speech with no scam indicators.\n\n"
        f"Channel: {channel or 'phone call or voice note'}\n"
        f"Sender number: {sender_number or 'none'}\n"
    )

    client = genai.Client(api_key=api_key.strip())
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiScamOutput,
                temperature=0.2,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise RuntimeError("Empty response from Gemini")

        parsed = _GeminiScamOutput.model_validate(json.loads(raw_text))
        score = max(0, min(int(parsed.risk_score), 100))
        level = parsed.risk_level

        return {
            "risk_score": score,
            "risk_level": level,
            "category": parsed.category.strip() or "General scam risk",
            "indicators": [
                {"label": item.label, "points": item.points} for item in parsed.indicators
            ],
            "explanation": parsed.explanation.strip(),
            "next_steps": NEXT_STEPS[level],
            "method": f"gemini-audio ({GEMINI_MODEL})",
        }
    finally:
        close_fn = getattr(client, "close", None)
        if callable(close_fn):
            try:
                close_fn()
            except Exception:
                pass

def _get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            return None
        return db.query(User).filter(User.id == UUID(user_id)).first()
    except Exception:
        return None


@router.post("")
def analyze(
    request: AnalysisRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(_get_optional_user),
):
    combined_text = (
        f"{request.text} {request.suspicious_url}".strip()
        if request.suspicious_url
        else request.text
    )
    result = analyze_message(
        text=combined_text,
        channel=request.channel,
        sender_number=request.sender_number,
        suspicious_url=request.suspicious_url,
    )

    if current_user is not None:
        record = AnalysisRecord(
            user_id=current_user.id,
            text=request.text,
            channel=request.channel,
            risk_score=result["risk_score"],
            risk_level=result["risk_level"],
            category=result["category"],
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return result


@router.get("/history", response_model=List[AnalysisHistoryItem])
def get_analysis_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(AnalysisRecord)
        .filter(AnalysisRecord.user_id == current_user.id)
        .order_by(AnalysisRecord.created_at.desc(), AnalysisRecord.id.desc())
        .all()
    )

@router.post("/audio")
async def analyze_audio(
    file: UploadFile = File(...),
    channel: Optional[str] = Form(default=None),
    sender_number: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(_get_optional_user),
):
    content_type = (file.content_type or "").lower().strip()
    if content_type not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio type: {content_type or 'unknown'}.",
        )

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Audio file exceeds the 5 MB limit.",
        )

    try:
        result = _analyze_audio_with_gemini(
            audio_bytes=audio_bytes,
            mime_type=content_type,
            channel=channel,
            sender_number=sender_number,
        )
    except Exception as exc:
        print("AUDIO GEMINI ERROR:", repr(exc))
        raise HTTPException(
            status_code=503,
            detail="Please type what the caller said.",
        )

    if current_user is not None:
        summary_text = f"[Audio: {file.filename or 'clip'}] {result['explanation']}"[:5000]
        record = AnalysisRecord(
            user_id=current_user.id,
            text=summary_text,
            channel=channel or "audio",
            risk_score=result["risk_score"],
            risk_level=result["risk_level"],
            category=result["category"],
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return result