"""
Internationalization (i18n) Module: Bilingual English and Hindi Translations.
Provides Hindi labels for navigation, headings, and system prototype banners.
"""

from typing import Dict, Any

TRANSLATIONS_HI = {
    # Navigation
    "Home": "मुख्य पृष्ठ",
    "My institution": "मेरा संस्थान",
    "Programs": "अनुमोदित पाठ्यक्रम",
    "Upload admissions": "प्रवेश अपलोड",
    "History": "इतिहास",
    "Exceptions inbox": "आपत्ति पेटिका",
    "Decisions history": "निर्णय इतिहास",
    "Overview": "राष्ट्रीय अवलोकन",
    "By state": "राज्यवार स्थिति",
    "Help": "सहायता एवं निर्देश",
    "Demo accounts": "डेमो खाते",
    "Sign in": "साइन इन",
    "Sign out": "साइन आउट",
    "Skip to main content": "मुख्य सामग्री पर जाएं",
    "Text size:": "पाठ का आकार:",
    "Language:": "भाषा:",
    "Government of India": "भारत सरकार",

    # Wordmark and Notices
    "Student Admission Verification Portal": "छात्र प्रवेश सत्यापन पोर्टल",
    "Prototype for demonstration. Not an official AICTE website. All data is synthetic.":
        "प्रदर्शन हेतु प्रोटोटाइप। आधिकारिक एआईसीटीई वेबसाइट नहीं है। समस्त डेटा काल्पनिक है।"
}


def translate(text: str, lang: str = "en") -> str:
    """Translates UI labels to Hindi if lang == 'hi', otherwise returns original English."""
    if lang == "hi" and text in TRANSLATIONS_HI:
        return TRANSLATIONS_HI[text]
    return text
