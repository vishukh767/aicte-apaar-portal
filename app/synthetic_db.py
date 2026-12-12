"""
Database Seeder for 40 Synthetic Technical Institutions and 120 Programs.
Strictly synthetic data. No real college names, codes, or individuals.
"""

from app.database import get_db_connection
from app.auth import hash_password

STATES_REGIONS = [
    ("Delhi", "Northern"),
    ("Uttar Pradesh", "Northern"),
    ("Maharashtra", "Western"),
    ("Gujarat", "Western"),
    ("Karnataka", "South-Western"),
    ("Tamil Nadu", "Southern"),
    ("Telangana", "South-Central"),
    ("West Bengal", "Eastern"),
]

PROGRAM_TEMPLATES = [
    ("Computer Science and Engineering", 180),
    ("Electronics and Communication Engineering", 60),
    ("Mechanical Engineering", 60),
]


def seed_institutions_and_programs():
    """Seeds 40 synthetic institutions and ~120 academic programs into the database."""
    conn = get_db_connection()
    try:
        inst_idx = 1
        default_pw = hash_password("Password@123")

        for state, region in STATES_REGIONS:
            for i in range(1, 6):
                inst_id = f"inst_{inst_idx:02d}"
                aicte_code = f"1-{1000 + inst_idx}"
                name = f"Institute of Technology & Science {inst_idx} ({state})"

                # Use inst_01 as the demo Apex Institute
                if inst_idx == 1:
                    inst_id = "inst_apex"
                    aicte_code = "1-DEMO-001"
                    name = "Apex Institute of Technology"

                conn.execute(
                    """
                    INSERT INTO institutions (id, aicte_code, name, state, region, institution_type)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        aicte_code = excluded.aicte_code,
                        name = excluded.name,
                        state = excluded.state,
                        region = excluded.region
                    """,
                    (inst_id, aicte_code, name, state, region, "Engineering and Technology")
                )

                # Create an institution admissions officer user
                email = f"admissions_{inst_idx:02d}@demo.aicte.gov.in"
                if inst_idx == 1:
                    email = "institution@demo.aicte.gov.in"

                conn.execute(
                    """
                    INSERT INTO users (id, email, name, role, institution_id, pw_hash)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(email) DO UPDATE SET
                        name = excluded.name,
                        institution_id = excluded.institution_id
                    """,
                    (f"user_{inst_id}", email, f"Admissions Officer ({name})", "institution", inst_id, default_pw)
                )

                # 3 Programs per institution = 120 programs
                for prog_name, intake in PROGRAM_TEMPLATES:
                    prog_id = f"prog_{inst_id}_{prog_name[:4].lower()}"
                    supernumerary = int(intake * 0.15)
                    conn.execute(
                        """
                        INSERT INTO programs (id, institution_id, academic_year, name, level, approved_intake, supernumerary_seats)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(institution_id, academic_year, name) DO UPDATE SET
                            approved_intake = excluded.approved_intake,
                            supernumerary_seats = excluded.supernumerary_seats
                        """,
                        (prog_id, inst_id, "2026-2027", prog_name, "Under Graduate", intake, supernumerary)
                    )

                inst_idx += 1

        conn.commit()
    finally:
        conn.close()
