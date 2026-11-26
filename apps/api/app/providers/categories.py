"""Curated business category catalog mapping UI categories to provider place types and keywords.

Important (Architecture §1.2 R7):
Google Places API (New) Table A defines broad types such as ``doctor``, ``dentist``, ``hospital``,
``pharmacy``, ``physiotherapist``, and ``veterinary_care``, whereas medical specialties like
*dermatologist*, *cardiologist*, or *pediatrician* are not distinct Table A types. Our catalog maps
specialties to ``includedType="doctor"`` combined with a specialty keyword so ``places:searchText``
retrieves accurate results.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CategorySpec:
    key: str
    label: str
    group: str
    keywords: tuple[str, ...]
    provider_types: dict[str, str]


CATEGORIES: tuple[CategorySpec, ...] = (
    # Healthcare & Medical
    CategorySpec(
        "doctor",
        "Doctors & Physicians",
        "Healthcare",
        ("doctor", "physician", "طبيب"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "dentist",
        "Dentists & Dental Clinics",
        "Healthcare",
        ("dentist", "dental clinic", "طبيب اسنان"),
        {"google_places": "dentist"},
    ),
    CategorySpec(
        "dermatologist",
        "Dermatologists & Skin Clinics",
        "Healthcare",
        ("dermatologist", "skin clinic", "طبيب جلدية"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "cardiologist",
        "Cardiologists & Heart Clinics",
        "Healthcare",
        ("cardiologist", "heart clinic", "طبيب قلب"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "pediatrician",
        "Pediatricians",
        "Healthcare",
        ("pediatrician", "children doctor", "طبيب اطفال"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "ophthalmologist",
        "Ophthalmologists & Eye Clinics",
        "Healthcare",
        ("ophthalmologist", "eye clinic", "طبيب عيون"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "orthopedic",
        "Orthopedic Surgeons",
        "Healthcare",
        ("orthopedic doctor", "bone clinic", "طبيب عظام"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "gynecologist",
        "OB-GYN & Women's Health",
        "Healthcare",
        ("gynecologist", "obstetrician", "طبيب نساء وتوليد"),
        {"google_places": "doctor"},
    ),
    CategorySpec(
        "clinic",
        "Medical Clinics & Centers",
        "Healthcare",
        ("medical clinic", "polyclinic", "عيادة طبية"),
        {"google_places": "medical_lab"},
    ),
    CategorySpec(
        "hospital", "Hospitals", "Healthcare", ("hospital", "مستشفى"), {"google_places": "hospital"}
    ),
    CategorySpec(
        "pharmacy", "Pharmacies", "Healthcare", ("pharmacy", "صيدلية"), {"google_places": "pharmacy"}
    ),
    CategorySpec(
        "physiotherapist",
        "Physiotherapy & Rehabilitation",
        "Healthcare",
        ("physiotherapist", "physical therapy", "علاج طبيعي"),
        {"google_places": "physiotherapist"},
    ),
    CategorySpec(
        "medical_lab",
        "Diagnostic & Analysis Labs",
        "Healthcare",
        ("medical laboratory", "diagnostic lab", "معمل تحاليل"),
        {"google_places": "medical_lab"},
    ),
    CategorySpec(
        "veterinary",
        "Veterinary Clinics",
        "Healthcare",
        ("veterinarian", "vet clinic", "عيادة بيطرية"),
        {"google_places": "veterinary_care"},
    ),
    # Food & Hospitality
    CategorySpec(
        "restaurant",
        "Restaurants",
        "Food & Hospitality",
        ("restaurant", "مطعم"),
        {"google_places": "restaurant"},
    ),
    CategorySpec(
        "cafe",
        "Cafes & Coffee Shops",
        "Food & Hospitality",
        ("cafe", "coffee shop", "كافيه"),
        {"google_places": "cafe"},
    ),
    CategorySpec(
        "bakery",
        "Bakeries & Pastry Shops",
        "Food & Hospitality",
        ("bakery", "pastry", "مخبز"),
        {"google_places": "bakery"},
    ),
    CategorySpec(
        "hotel",
        "Hotels & Resorts",
        "Food & Hospitality",
        ("hotel", "resort", "فندق"),
        {"google_places": "hotel"},
    ),
    # Professional & B2B Services
    CategorySpec(
        "lawyer",
        "Law Firms & Attorneys",
        "Professional Services",
        ("lawyer", "law firm", "attorney", "مكتب محاماة"),
        {"google_places": "lawyer"},
    ),
    CategorySpec(
        "accounting",
        "Accountants & Tax Advisors",
        "Professional Services",
        ("accountant", "accounting firm", "محاسب قانوني"),
        {"google_places": "accounting"},
    ),
    CategorySpec(
        "real_estate",
        "Real Estate Agencies",
        "Professional Services",
        ("real estate agency", "property broker", "عقارات"),
        {"google_places": "real_estate_agency"},
    ),
    CategorySpec(
        "insurance",
        "Insurance Agencies",
        "Professional Services",
        ("insurance agency", "شركة تأمين"),
        {"google_places": "insurance_agency"},
    ),
    CategorySpec(
        "marketing_agency",
        "Marketing & Digital Agencies",
        "Professional Services",
        ("marketing agency", "advertising agency", "شركة تسويق"),
        {"google_places": "consultant"},
    ),
    CategorySpec(
        "software_company",
        "Software & IT Services",
        "Professional Services",
        ("software company", "IT services", "شركة برمجيات"),
        {"google_places": "consultant"},
    ),
    # Beauty, Fitness & Wellness
    CategorySpec(
        "gym",
        "Gyms & Fitness Centers",
        "Fitness & Wellness",
        ("gym", "fitness center", "جيم"),
        {"google_places": "gym"},
    ),
    CategorySpec(
        "beauty_salon",
        "Beauty Salons",
        "Fitness & Wellness",
        ("beauty salon", "hair salon", "صالون تجميل"),
        {"google_places": "beauty_salon"},
    ),
    CategorySpec(
        "spa",
        "Spas & Wellness Centers",
        "Fitness & Wellness",
        ("spa", "wellness center"),
        {"google_places": "spa"},
    ),
    # Retail & Commerce
    CategorySpec(
        "clothing_store",
        "Clothing & Apparel Stores",
        "Retail",
        ("clothing store", "fashion boutique"),
        {"google_places": "clothing_store"},
    ),
    CategorySpec(
        "electronics_store",
        "Electronics & Computer Stores",
        "Retail",
        ("electronics store", "computer shop"),
        {"google_places": "electronics_store"},
    ),
    CategorySpec(
        "furniture_store",
        "Furniture & Home Decor",
        "Retail",
        ("furniture store", "home decor"),
        {"google_places": "furniture_store"},
    ),
    CategorySpec(
        "supermarket",
        "Supermarkets & Grocery",
        "Retail",
        ("supermarket", "grocery store"),
        {"google_places": "supermarket"},
    ),
    # Home & Automotive
    CategorySpec(
        "general_contractor",
        "Contractors & Construction",
        "Home & Construction",
        ("general contractor", "construction company", "شركة مقاولات"),
        {"google_places": "general_contractor"},
    ),
    CategorySpec(
        "electrician",
        "Electricians",
        "Home & Construction",
        ("electrician", "electrical services"),
        {"google_places": "electrician"},
    ),
    CategorySpec(
        "plumber",
        "Plumbers",
        "Home & Construction",
        ("plumber", "plumbing services"),
        {"google_places": "plumber"},
    ),
    CategorySpec(
        "car_repair",
        "Auto Repair & Service Centers",
        "Automotive",
        ("car repair", "auto service"),
        {"google_places": "car_repair"},
    ),
    CategorySpec(
        "car_dealer",
        "Car Dealerships",
        "Automotive",
        ("car dealer", "auto showroom"),
        {"google_places": "car_dealer"},
    ),
    # Education
    CategorySpec(
        "school",
        "Schools & Academies",
        "Education",
        ("school", "academy", "مدرسة"),
        {"google_places": "school"},
    ),
    CategorySpec(
        "university",
        "Universities & Colleges",
        "Education",
        ("university", "college", "جامعة"),
        {"google_places": "university"},
    ),
)

CATEGORIES_BY_KEY: dict[str, CategorySpec] = {c.key: c for c in CATEGORIES}
CATEGORY_GROUPS: tuple[str, ...] = tuple(dict.fromkeys(c.group for c in CATEGORIES))


def get_category(key: str) -> CategorySpec | None:
    return CATEGORIES_BY_KEY.get(key.strip().lower())
