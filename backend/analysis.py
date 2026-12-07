from datetime import datetime
import re
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from analysis_models import AnalysisRecord
from auth import get_current_user
from auth_models import User
from auth_utils import decode_access_token
from database import get_db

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
    result = analyze_text(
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