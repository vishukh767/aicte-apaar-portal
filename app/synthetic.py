"""
Synthetic Data Generator (Fixed Seed: 42)
Generates 10,000 synthetic admission records across 40 institutions and 120 programs.
Produces uploadable CSVs and ground_truth.json for automated test verification.
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Any, List

from app.config import DATA_DIR
from app.gateway import register_mock_identity, inject_failure, reset_mock_gateway
from app.synthetic_db import seed_institutions_and_programs, STATES_REGIONS, PROGRAM_TEMPLATES

SYNTHETIC_DIR = DATA_DIR / "synthetic"
SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
CSV_DIR = SYNTHETIC_DIR / "csvs"
CSV_DIR.mkdir(parents=True, exist_ok=True)

FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh", "Muhammad", "Sai", "Arnav", "Ayaan", "Krishna", "Ishaan", "Shaurya", "Atharva", "Advik", "Pranav", "Advaith", "Aaryan", "Dhruv", "Kabir", "Diya", "Saanvi", "Ananya", "Aadhya", "Pari", "Chiara", "Riya", "Anushka", "Isha", "Navya"]
LAST_NAMES = ["Sharma", "Verma", "Patel", "Gupta", "Reddy", "Iyer", "Nair", "Rao", "Kumar", "Singh", "Das", "Banerjee", "Mehta", "Chopra", "Joshi", "Bhat", "Deshmukh", "Kulkarni", "Pillai", "Mishra"]

CUTOFF_DATE = date(2026, 9, 30)


def generate_synthetic_dataset(seed: int = 42) -> Dict[str, Any]:
    """Generates 10,000 synthetic admission records with exact seeded cases from 03-trd.md section 10."""
    rng = random.Random(seed)
    reset_mock_gateway()
    seed_institutions_and_programs()

    institutions = [("inst_apex" if i == 1 else f"inst_{i:02d}") for i in range(1, 41)]
    programs = [p[0] for p in PROGRAM_TEMPLATES]

    ground_truth = {
        "over_limit_programs": [],
        "quota_over_limit_programs": [],
        "cross_college_duplicates": [],
        "provisional_records": [],
        "provisional_expired": [],
        "invalid_ids": [],
        "gateway_failures": [],
        "clean_records_count": 0,
        "total_records": 10000,
        "exceptions": []  # List of dicts for exact test comparison
    }

    # Tracking allocations per institution and program
    records_by_inst: Dict[str, List[Dict[str, Any]]] = {inst: [] for inst in institutions}

    apaar_counter = 100000000000
    used_apaar_ids: List[str] = []

    # 1. Generate baseline clean pool of students (~9,200 students)
    # 40 institutions x ~230 students = 9,200 baseline
    for inst in institutions:
        for prog in programs:
            intake = 180 if "Computer" in prog else 60
            # Target clean admissions well below intake: e.g. 45 for 60, 140 for 180
            clean_count = 45 if intake == 60 else 140
            for i in range(clean_count):
                apaar_counter += 1
                apaar_id = str(apaar_counter)
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                birth_year = rng.randint(2004, 2008)
                adm_date = CUTOFF_DATE - timedelta(days=rng.randint(5, 60))

                register_mock_identity(apaar_id, name, birth_year, "active")
                used_apaar_ids.append(apaar_id)

                records_by_inst[inst].append({
                    "apaar_id": apaar_id,
                    "full_name": name,
                    "birth_year": birth_year,
                    "program_name": prog,
                    "category": "General",
                    "quota_type": "general",
                    "admission_date": adm_date.strftime("%Y-%m-%d"),
                    "institution_id": inst
                })

    # 2. Seed Case 1: 6 programs over approved intake (e.g. 6 programs in first 3 institutions)
    # Approved intake: 60 -> we add 65 students (5 over limit per program)
    over_limit_targets = [
        ("inst_apex", "Mechanical Engineering", 60, 6),
        ("inst_apex", "Electronics and Communication Engineering", 60, 5),
        ("inst_02", "Mechanical Engineering", 60, 4),
        ("inst_02", "Electronics and Communication Engineering", 60, 4),
        ("inst_03", "Mechanical Engineering", 60, 5),
        ("inst_04", "Mechanical Engineering", 60, 5),
    ]
    for inst, prog, intake, excess in over_limit_targets:
        current_in_prog = [r for r in records_by_inst[inst] if r["program_name"] == prog]
        needed_to_reach_cap = intake - len(current_in_prog)
        # Fill up to cap
        for _ in range(needed_to_reach_cap):
            apaar_counter += 1
            aid = str(apaar_counter)
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            byear = 2005
            adm_date = CUTOFF_DATE - timedelta(days=50)
            register_mock_identity(aid, name, byear, "active")
            records_by_inst[inst].append({
                "apaar_id": aid, "full_name": name, "birth_year": byear,
                "program_name": prog, "category": "General", "quota_type": "general",
                "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
            })
        # Add the excess over limit
        for e in range(excess):
            apaar_counter += 1
            aid = str(apaar_counter)
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            byear = 2005
            adm_date = CUTOFF_DATE - timedelta(days=10 - e)
            register_mock_identity(aid, name, byear, "active")
            rec = {
                "apaar_id": aid, "full_name": name, "birth_year": byear,
                "program_name": prog, "category": "General", "quota_type": "general",
                "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
            }
            records_by_inst[inst].append(rec)
            ground_truth["exceptions"].append({
                "apaar_id": aid, "apaar_last4": aid[-4:], "institution_id": inst,
                "program_name": prog, "expected_reason": "over_limit"
            })
        ground_truth["over_limit_programs"].append({"inst": inst, "prog": prog, "excess": excess})

    # 3. Seed Case 2: 4 programs over quota cap (TFW cap = 5% of intake = 3 seats for intake 60)
    # We inject 5 TFW students (2 over quota cap)
    quota_targets = [
        ("inst_05", "Computer Science and Engineering", 180, 9, 3), # cap 9 (5% of 180), add 12 (3 excess)
        ("inst_06", "Computer Science and Engineering", 180, 9, 2), # cap 9, add 11 (2 excess)
        ("inst_07", "Mechanical Engineering", 60, 3, 2), # cap 3 (5% of 60), add 5 (2 excess)
        ("inst_08", "Mechanical Engineering", 60, 3, 2), # cap 3, add 5 (2 excess)
    ]
    for inst, prog, intake, cap, excess in quota_targets:
        # Add cap + excess TFW students
        for i in range(cap + excess):
            apaar_counter += 1
            aid = str(apaar_counter)
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            byear = 2006
            adm_date = CUTOFF_DATE - timedelta(days=40 - i)
            register_mock_identity(aid, name, byear, "active")
            rec = {
                "apaar_id": aid, "full_name": name, "birth_year": byear,
                "program_name": prog, "category": "General", "quota_type": "tfw",
                "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
            }
            records_by_inst[inst].append(rec)
            if i >= cap:
                ground_truth["exceptions"].append({
                    "apaar_id": aid, "apaar_last4": aid[-4:], "institution_id": inst,
                    "program_name": prog, "expected_reason": "quota_over_limit"
                })
        ground_truth["quota_over_limit_programs"].append({"inst": inst, "prog": prog, "excess": excess})

    # 4. Seed Case 3: 60 students admitted at two colleges (30 duplicate pairs)
    for d in range(30):
        apaar_counter += 1
        aid = str(apaar_counter)
        name = f"DuplicateStudent_{d+1} {rng.choice(LAST_NAMES)}"
        byear = 2006
        register_mock_identity(aid, name, byear, "active")

        inst_a = institutions[d % 20]
        inst_b = institutions[20 + (d % 20)]

        rec_a = {
            "apaar_id": aid, "full_name": name, "birth_year": byear,
            "program_name": "Computer Science and Engineering", "category": "General", "quota_type": "general",
            "admission_date": (CUTOFF_DATE - timedelta(days=30)).strftime("%Y-%m-%d"), "institution_id": inst_a
        }
        rec_b = {
            "apaar_id": aid, "full_name": name, "birth_year": byear,
            "program_name": "Electronics and Communication Engineering", "category": "General", "quota_type": "general",
            "admission_date": (CUTOFF_DATE - timedelta(days=25)).strftime("%Y-%m-%d"), "institution_id": inst_b
        }
        records_by_inst[inst_a].append(rec_a)
        records_by_inst[inst_b].append(rec_b)

        ground_truth["cross_college_duplicates"].append({
            "apaar_id": aid, "apaar_last4": aid[-4:], "inst_a": inst_a, "inst_b": inst_b
        })
        ground_truth["exceptions"].append({
            "apaar_id": aid, "apaar_last4": aid[-4:], "institution_id": inst_b,
            "program_name": rec_b["program_name"], "expected_reason": "duplicate_other_college"
        })

    # 5. Seed Case 4: 300 without APAAR IDs (Provisional queue; 50 expired > 30 days)
    for p in range(300):
        inst = institutions[p % 40]
        is_expired = (p < 50)
        days_ago = 45 if is_expired else 15
        adm_date = CUTOFF_DATE - timedelta(days=days_ago)
        name = f"ProvisionalStudent_{p+1} {rng.choice(LAST_NAMES)}"

        rec = {
            "apaar_id": "", # Missing APAAR ID
            "full_name": name, "birth_year": 2006,
            "program_name": "Computer Science and Engineering", "category": "General", "quota_type": "general",
            "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
        }
        records_by_inst[inst].append(rec)
        expected = "provisional_expired" if is_expired else "provisional"
        ground_truth["exceptions"].append({
            "apaar_id": "", "apaar_last4": None, "institution_id": inst,
            "full_name": name, "expected_reason": expected
        })

    # 6. Seed Case 5: 100 invalid IDs (Format errors)
    for inv in range(100):
        inst = institutions[inv % 40]
        invalid_id = f"INVALID_{inv:04d}" if inv % 2 == 0 else f"9999{inv:02d}" # Bad format/length
        name = f"InvalidIDStudent_{inv+1} {rng.choice(LAST_NAMES)}"
        adm_date = CUTOFF_DATE - timedelta(days=20)

        rec = {
            "apaar_id": invalid_id, "full_name": name, "birth_year": 2006,
            "program_name": "Mechanical Engineering", "category": "General", "quota_type": "general",
            "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
        }
        records_by_inst[inst].append(rec)
        ground_truth["invalid_ids"].append({"apaar_id": invalid_id, "inst": inst})
        ground_truth["exceptions"].append({
            "apaar_id": invalid_id, "apaar_last4": invalid_id[-4:], "institution_id": inst,
            "expected_reason": "id_invalid"
        })

    # 7. Seed Case 6: 20 gateway failures
    for g in range(20):
        inst = institutions[10 + (g % 20)]
        apaar_counter += 1
        aid = str(apaar_counter)
        inject_failure(aid)
        name = f"GatewayFailStudent_{g+1} {rng.choice(LAST_NAMES)}"
        adm_date = CUTOFF_DATE - timedelta(days=15)

        rec = {
            "apaar_id": aid, "full_name": name, "birth_year": 2006,
            "program_name": "Computer Science and Engineering", "category": "General", "quota_type": "general",
            "admission_date": adm_date.strftime("%Y-%m-%d"), "institution_id": inst
        }
        records_by_inst[inst].append(rec)
        ground_truth["gateway_failures"].append({"apaar_id": aid, "inst": inst})
        ground_truth["exceptions"].append({
            "apaar_id": aid, "apaar_last4": aid[-4:], "institution_id": inst,
            "expected_reason": "could_not_check"
        })

    # Trim or pad to exactly 10,000 records total across all 40 institutions
    total_records = sum(len(recs) for recs in records_by_inst.values())
    if total_records < 10000:
        deficit = 10000 - total_records
        for k in range(deficit):
            inst = institutions[k % 40]
            apaar_counter += 1
            aid = str(apaar_counter)
            name = f"CleanStudent_{k+1} {rng.choice(LAST_NAMES)}"
            register_mock_identity(aid, name, 2006, "active")
            records_by_inst[inst].append({
                "apaar_id": aid, "full_name": name, "birth_year": 2006,
                "program_name": "Computer Science and Engineering", "category": "General", "quota_type": "general",
                "admission_date": (CUTOFF_DATE - timedelta(days=20)).strftime("%Y-%m-%d"), "institution_id": inst
            })

    # Write CSV files per institution
    fieldnames = ["apaar_id", "full_name", "birth_year", "program_name", "category", "quota_type", "admission_date"]
    for inst, recs in records_by_inst.items():
        csv_file = CSV_DIR / f"{inst}_admissions.csv"
        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in recs:
                row_copy = {k: r[k] for k in fieldnames}
                writer.writerow(row_copy)

    # Copy apex CSV directly to data/synthetic/apex_admissions.csv for direct demo upload
    apex_source = CSV_DIR / "inst_apex_admissions.csv"
    if apex_source.exists():
        with open(apex_source, "r", encoding="utf-8") as src, open(SYNTHETIC_DIR / "apex_admissions.csv", "w", encoding="utf-8") as dst:
            dst.write(src.read())

    # Save ground_truth.json
    gt_file = SYNTHETIC_DIR / "ground_truth.json"
    with open(gt_file, "w", encoding="utf-8") as f:
        json.dump(ground_truth, f, indent=2)

    return ground_truth
