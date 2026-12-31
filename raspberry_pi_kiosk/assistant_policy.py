"""Shared boundary for text, recognized speech, local retrieval and public memory."""
import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


def contains_identifier(text):
    text = normalize(text).casefold()
    if re.search(r"\S+@\S+|\b(?:otp|passcode|one[ -]time (?:password|code)|verification code|"
                 r"roll[ ._-]?(?:number|no|id)|reg(?:istration)?[ ._-]?(?:number|no)|"
                 r"student[ _-]?id(?! cards?\b)|registered (?:mobile|phone)|my (?:mobile|phone|email|number))\b", text):
        return True
    if re.search(r"(?:\d[ +()./_-]*){6,}", text):
        return True
    if re.search(r"\b(?:\d{2}[a-z0-9_-]{3,16}\d{2}|[a-z]{1,8}[-_]?\d{4,}|"
                 r"\d{2}[ -]?[a-z]\d{2}[ -]?[a-z][ -]?\d{3,})\b", text):
        return True
    return bool(re.search(r"\b(?:(?:zero|one|two|three|four|five|six|seven|eight|nine|oh|\d)[ ,.-]*){6,}\b",
                          text))


def requires_private_entry(text):
    text = normalize(text).casefold()
    if contains_identifier(text):
        return True
    if re.search(r"\b(?:private results|proctor (?:notes|observations)|student (?:details|records?|marks)|"
                 r"(?:my|his|her|their) (?:profile|transcript|report|academic record|proctor|roll)|"
                 r"academic (?:history|records?|performance)|student profiles?|report card)\b", text):
        return True
    if not re.search(r"\b(?:marks?|results?|grades?|sgpa|cgpa|gpa|attendance|scores?|transcripts?|"
                     r"backlogs?|rank|gradesheet|mark ?sheet|scorecard)\b", text):
        return False
    if re.search(r"\b(?:my|mine|his|her|their|our|son|daughter|child|student's|for student)\b|"
                 r"['’]s\b|\b(?:marks?|attendance|cgpa|sgpa|grades?|scores?)\s*(?:is|of|=|:)\s*\d", text):
        return True
    # Public rules and office routing are in the reviewed FAQ. Ambiguous record requests stay local.
    return not re.search(r"\b(?:minimum|required|policy|rules?|requirements?|shortages?|shortfall|"
                         r"mentoring|threshold|who (?:handles|can help)|where (?:do|should) i (?:go|ask)|"
                         r"what (?:is|does) (?:an? )?(?:sgpa|cgpa)|how (?:is|are) .+tracked)\b", text)


def visit_intent(text):
    text = normalize(text).casefold()
    if re.search(r"\b(?:when|why|reasons?|which issues|what requires|do i need to)\b", text):
        return False
    return bool(re.search(
        r"\b(?:check[ -]?in|(?:book|request|schedule|make|need|want)\b.{0,24}\b(?:appointment|meeting)|"
        r"(?:meet|visit|see) (?:the )?(?:hod|head of (?:the )?department))\b", text
    ))
