"""Synthetic CRM fixtures for the interactive workspace."""

from typing import Any

DEMO_PROJECTS: list[dict[str, Any]] = [
    {
        "id": "proj-cairo-healthcare",
        "name": "Greater Cairo Medical & Dental Directory",
        "description": "High-priority dental, dermatology, and specialty clinics across Cairo & Giza.",
        "color": "#4F46E5",
        "created_at": "2026-11-20T09:00:00Z",
    },
    {
        "id": "proj-zayed-expansion",
        "name": "Sheikh Zayed & 6th of October Clinics",
        "description": "Outreach campaign targeting clinics without modern booking websites.",
        "color": "#0EA5E9",
        "created_at": "2026-11-22T11:30:00Z",
    },
    {
        "id": "proj-alex-specialists",
        "name": "Alexandria Coastal Healthcare Network",
        "description": "Cardiology, ophthalmology, and diagnostic labs in Alexandria.",
        "color": "#10B981",
        "created_at": "2026-11-24T14:15:00Z",
    },
]

DEMO_SAVED_CONFIGS: list[dict[str, Any]] = [
    {
        "id": "cfg-cairo-dentists",
        "name": "All Dentists in Cairo (10 km)",
        "provider": "demo",
        "category_key": "dentist",
        "keywords": "dental implant clinic",
        "field_tier": "enterprise",
        "areas": [
            {
                "type": "circle",
                "center": {"lat": 30.0444, "lng": 31.2357},
                "radius_m": 10000,
                "label": "Central Cairo",
            }
        ],
        "filters": {},
    },
    {
        "id": "cfg-zayed-derm",
        "name": "Dermatologists within 15 km of Sheikh Zayed",
        "provider": "demo",
        "category_key": "dermatologist",
        "keywords": "dermatology laser clinic",
        "field_tier": "enterprise_atmosphere",
        "areas": [
            {
                "type": "circle",
                "center": {"lat": 30.0385, "lng": 30.9833},
                "radius_m": 15000,
                "label": "Sheikh Zayed City",
            }
        ],
        "filters": {},
    },
    {
        "id": "cfg-alex-clinics",
        "name": "All Clinics in Alexandria without Websites",
        "provider": "demo",
        "category_key": "clinic",
        "keywords": "poly-clinic medical center",
        "field_tier": "enterprise",
        "areas": [
            {
                "type": "circle",
                "center": {"lat": 31.2001, "lng": 29.9187},
                "radius_m": 12000,
                "label": "Alexandria Corniche",
            }
        ],
        "filters": {"has_website": False},
    },
]

DEMO_TEAM_MEMBERS: list[dict[str, Any]] = [
    {
        "id": "usr-owner-1",
        "full_name": "Khalid Al-Mansoor",
        "email": "khalid@maplead.io",
        "role": "owner",
        "status": "active",
        "assigned_leads": 0,
    },
    {
        "id": "usr-admin-2",
        "full_name": "Nour El-Din Hassan",
        "email": "nour.hassan@maplead.io",
        "role": "admin",
        "status": "active",
        "assigned_leads": 0,
    },
    {
        "id": "usr-mgr-3",
        "full_name": "Salma Farouk",
        "email": "salma.farouk@maplead.io",
        "role": "manager",
        "status": "active",
        "assigned_leads": 0,
    },
    {
        "id": "usr-mem-4",
        "full_name": "Omar Abdelrahman",
        "email": "omar.a@maplead.io",
        "role": "member",
        "status": "active",
        "assigned_leads": 0,
    },
    {
        "id": "usr-view-5",
        "full_name": "Laila Mostafa",
        "email": "laila.m@maplead.io",
        "role": "viewer",
        "status": "active",
        "assigned_leads": 0,
    },
]
