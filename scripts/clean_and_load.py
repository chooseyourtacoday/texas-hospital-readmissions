#!/usr/bin/env python3
"""Clean CMS extracts, document dropped rows, and load SQLite.

CMS files mix numbers with labels such as 'N/A', 'Not Available', and
'Too Few to Report'. This script converts those labels to NULL, keeps a
status flag, and joins tables on the 6-character CMS Certification Number
(Facility ID / CCN).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DB_PATH = PROCESSED / "texas_hospitals.sqlite"
CLEANING_LOG = PROCESSED / "cleaning_log.json"
CLEANING_MD = PROCESSED / "cleaning_log.md"

# Core DFW counties requested for this project. Allen, TX is in Collin County.
DFW_CORE_COUNTIES = ("COLLIN", "DALLAS", "DENTON", "TARRANT")

MEASURE_MAP = {
    "READM-30-AMI-HRRP": "AMI",
    "READM-30-HF-HRRP": "HF",
    "READM-30-PN-HRRP": "PN",
    "READM-30-COPD-HRRP": "COPD",
    "READM-30-CABG-HRRP": "CABG",
    "READM-30-HIP-KNEE-HRRP": "HIP_KNEE",
}

MEASURE_LABELS = {
    "AMI": "Heart attack (AMI)",
    "HF": "Heart failure",
    "PN": "Pneumonia",
    "COPD": "COPD",
    "CABG": "CABG surgery",
    "HIP_KNEE": "Hip/knee replacement",
}

NULL_TOKENS = {
    "",
    "n/a",
    "na",
    "not available",
    "not applicable",
    "too few to report",
    ".",
    "-",
}

OWNERSHIP_GROUP = {
    "Proprietary": "For-profit",
    "Physician": "For-profit",
    "Voluntary non-profit - Private": "Non-profit",
    "Voluntary non-profit - Other": "Non-profit",
    "Voluntary non-profit - Church": "Non-profit",
    "Government - Hospital District or Authority": "Government",
    "Government - Local": "Government",
    "Government - State": "Government",
    "Government - Federal": "Government",
    "Veterans Health Administration": "Federal / VA / DoD",
    "Department of Defense": "Federal / VA / DoD",
}


def pad_ccn(value: object) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if text == "" or text.lower() in NULL_TOKENS:
        return None
    if text.endswith(".0"):
        text = text[:-2]
    return text.zfill(6)


def is_null_token(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    return str(value).strip().lower() in NULL_TOKENS


def to_float(value: object) -> float | None:
    if is_null_token(value):
        return None
    text = str(value).strip().replace("%", "").replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def to_int(value: object) -> int | None:
    number = to_float(value)
    if number is None:
        return None
    return int(number)


def parse_date(value: object) -> str | None:
    if is_null_token(value):
        return None
    parsed = pd.to_datetime(str(value).strip(), format="%m/%d/%Y", errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(str(value).strip(), errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.strftime("%Y-%m-%d")


def ownership_group(value: object) -> str | None:
    if is_null_token(value):
        return None
    text = str(value).strip()
    return OWNERSHIP_GROUP.get(text, "Other")


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Accept either CMS CSV headers or datastore API field names."""
    renamed = {}
    for col in frame.columns:
        key = (
            str(col)
            .strip()
            .lower()
            .replace("/", "_")
            .replace("-", "_")
            .replace(" ", "_")
        )
        renamed[col] = key
    out = frame.rename(columns=renamed)
    # CMS CSV uses city/town and county/parish; the API uses citytown and countyparish.
    aliases = {
        "city_town": "citytown",
        "county_parish": "countyparish",
    }
    return out.rename(columns=aliases)


def load_footnotes() -> dict[str, str]:
    path = RAW / "cms_footnote_crosswalk.csv"
    if not path.exists():
        return {}
    frame = normalize_columns(pd.read_csv(path, dtype=str))
    mapping = {}
    for _, row in frame.iterrows():
        mapping[str(row["footnote"]).strip()] = str(row["footnote_text"]).strip()
    return mapping


def footnote_text(value: object, lookup: dict[str, str]) -> str | None:
    if is_null_token(value):
        return None
    parts = [part.strip() for part in str(value).split(",") if part.strip()]
    texts = [lookup.get(part, f"Footnote {part}") for part in parts]
    return "; ".join(texts) if texts else None


def clean_hospitals(log: dict) -> pd.DataFrame:
    raw = normalize_columns(pd.read_csv(RAW / "texas_hospital_general_information.csv", dtype=str))
    log["hospital_general_information"] = {"raw_rows": int(len(raw))}
    raw["facility_id"] = raw["facility_id"].map(pad_ccn)
    missing_id = raw["facility_id"].isna()
    log["hospital_general_information"]["dropped_missing_facility_id"] = int(missing_id.sum())
    hospitals = raw.loc[~missing_id].copy()

    duplicate_mask = hospitals["facility_id"].duplicated(keep="first")
    log["hospital_general_information"]["dropped_duplicate_facility_id"] = int(duplicate_mask.sum())
    hospitals = hospitals.loc[~duplicate_mask].copy()

    hospitals["hospital_overall_rating_raw"] = hospitals["hospital_overall_rating"]
    hospitals["hospital_overall_rating"] = hospitals["hospital_overall_rating"].map(to_int)
    hospitals["county"] = hospitals["countyparish"].str.strip().str.upper()
    hospitals["city"] = hospitals["citytown"].str.strip()
    hospitals["ownership_group"] = hospitals["hospital_ownership"].map(ownership_group)
    hospitals["dfw_core"] = hospitals["county"].isin(DFW_CORE_COUNTIES).astype(int)
    hospitals["in_hrrp_file"] = 0
    keep = [
        "facility_id",
        "facility_name",
        "address",
        "city",
        "state",
        "zip_code",
        "county",
        "telephone_number",
        "hospital_type",
        "hospital_ownership",
        "ownership_group",
        "emergency_services",
        "hospital_overall_rating",
        "hospital_overall_rating_raw",
        "hospital_overall_rating_footnote",
        "dfw_core",
        "in_hrrp_file",
    ]
    hospitals = hospitals[keep]
    log["hospital_general_information"]["kept_rows"] = int(len(hospitals))
    return hospitals


def clean_hrrp(footnotes: dict[str, str], log: dict) -> pd.DataFrame:
    raw = normalize_columns(pd.read_csv(RAW / "texas_hrrp.csv", dtype=str))
    log["hrrp"] = {"raw_rows": int(len(raw))}
    raw["facility_id"] = raw["facility_id"].map(pad_ccn)
    missing_id = raw["facility_id"].isna()
    log["hrrp"]["dropped_missing_facility_id"] = int(missing_id.sum())
    frame = raw.loc[~missing_id].copy()

    unknown_measure = ~frame["measure_name"].isin(MEASURE_MAP)
    log["hrrp"]["dropped_unknown_measure"] = int(unknown_measure.sum())
    frame = frame.loc[~unknown_measure].copy()

    frame["measure_id"] = frame["measure_name"].map(MEASURE_MAP)
    duplicate_mask = frame.duplicated(["facility_id", "measure_id"], keep="first")
    log["hrrp"]["dropped_duplicate_facility_measure"] = int(duplicate_mask.sum())
    frame = frame.loc[~duplicate_mask].copy()

    frame["measure_label"] = frame["measure_id"].map(MEASURE_LABELS)
    frame["discharges_raw"] = frame["number_of_discharges"]
    frame["readmissions_raw"] = frame["number_of_readmissions"]
    frame["err_raw"] = frame["excess_readmission_ratio"]
    frame["number_of_discharges"] = frame["number_of_discharges"].map(to_int)
    frame["number_of_readmissions"] = frame["number_of_readmissions"].map(to_int)
    frame["excess_readmission_ratio"] = frame["excess_readmission_ratio"].map(to_float)
    frame["predicted_readmission_rate"] = frame["predicted_readmission_rate"].map(to_float)
    frame["expected_readmission_rate"] = frame["expected_readmission_rate"].map(to_float)
    frame["start_date"] = frame["start_date"].map(parse_date)
    frame["end_date"] = frame["end_date"].map(parse_date)
    frame["footnote"] = frame["footnote"].fillna("").str.strip()
    frame["footnote_text"] = frame["footnote"].map(lambda value: footnote_text(value, footnotes))
    frame["err_available"] = frame["excess_readmission_ratio"].notna().astype(int)
    frame["err_gt_1"] = (frame["excess_readmission_ratio"] > 1).astype("Int64")
    frame.loc[frame["excess_readmission_ratio"].isna(), "err_gt_1"] = pd.NA
    frame["readmissions_suppressed"] = (
        frame["readmissions_raw"].fillna("").str.strip().str.lower().eq("too few to report")
    ).astype(int)

    log["hrrp"]["kept_rows"] = int(len(frame))
    log["hrrp"]["rows_with_err"] = int(frame["err_available"].sum())
    log["hrrp"]["rows_err_unavailable"] = int((frame["err_available"] == 0).sum())
    log["hrrp"]["rows_readmissions_too_few_to_report"] = int(frame["readmissions_suppressed"].sum())
    log["hrrp"]["footnote_counts"] = (
        frame["footnote"].replace("", "(none)").value_counts(dropna=False).to_dict()
    )
    log["hrrp"]["unavailable_err_by_footnote"] = (
        frame.loc[frame["err_available"] == 0, "footnote"]
        .replace("", "(none)")
        .value_counts(dropna=False)
        .to_dict()
    )
    # Rows with no ERR stay in the table so suppression can be counted.
    # They are excluded later by SQL filters of err_available = 1.
    log["hrrp"]["note"] = (
        "HRRP rows with N/A or suppressed values were kept and flagged. "
        "Analyses of ERR use only rows where excess_readmission_ratio is present."
    )
    keep = [
        "facility_id",
        "facility_name",
        "state",
        "measure_name",
        "measure_id",
        "measure_label",
        "number_of_discharges",
        "discharges_raw",
        "footnote",
        "footnote_text",
        "excess_readmission_ratio",
        "err_raw",
        "predicted_readmission_rate",
        "expected_readmission_rate",
        "number_of_readmissions",
        "readmissions_raw",
        "readmissions_suppressed",
        "start_date",
        "end_date",
        "err_available",
        "err_gt_1",
    ]
    return frame[keep]


def clean_hcahps(footnotes: dict[str, str], log: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = normalize_columns(pd.read_csv(RAW / "texas_hcahps.csv", dtype=str))
    log["hcahps"] = {"raw_rows": int(len(raw))}
    raw["facility_id"] = raw["facility_id"].map(pad_ccn)
    missing_id = raw["facility_id"].isna()
    log["hcahps"]["dropped_missing_facility_id"] = int(missing_id.sum())
    frame = raw.loc[~missing_id].copy()

    frame["patient_survey_star_rating_raw"] = frame["patient_survey_star_rating"]
    frame["patient_survey_star_rating"] = frame["patient_survey_star_rating"].map(to_int)
    frame["hcahps_answer_percent"] = frame["hcahps_answer_percent"].map(to_float)
    frame["hcahps_linear_mean_value"] = frame["hcahps_linear_mean_value"].map(to_float)
    frame["number_of_completed_surveys"] = frame["number_of_completed_surveys"].map(to_int)
    frame["survey_response_rate_percent"] = frame["survey_response_rate_percent"].map(to_float)
    frame["start_date"] = frame["start_date"].map(parse_date)
    frame["end_date"] = frame["end_date"].map(parse_date)
    frame["star_footnote_text"] = frame["patient_survey_star_rating_footnote"].map(
        lambda value: footnote_text(value, footnotes)
    )

    star = frame.loc[frame["hcahps_measure_id"] == "H_STAR_RATING"].copy()
    duplicate_star = star["facility_id"].duplicated(keep="first")
    log["hcahps"]["dropped_duplicate_star_rating_rows"] = int(duplicate_star.sum())
    star = star.loc[~duplicate_star].copy()
    hospital = pd.DataFrame(
        {
            "facility_id": star["facility_id"],
            "hcahps_star_rating": star["patient_survey_star_rating"],
            "hcahps_star_rating_raw": star["patient_survey_star_rating_raw"],
            "hcahps_star_footnote": star["patient_survey_star_rating_footnote"],
            "hcahps_star_footnote_text": star["star_footnote_text"],
            "hcahps_completed_surveys": star["number_of_completed_surveys"],
            "hcahps_response_rate_percent": star["survey_response_rate_percent"],
            "hcahps_start_date": star["start_date"],
            "hcahps_end_date": star["end_date"],
        }
    )
    log["hcahps"]["kept_long_rows"] = int(len(frame))
    log["hcahps"]["hospital_star_rows"] = int(len(hospital))
    log["hcahps"]["hospitals_with_numeric_star"] = int(hospital["hcahps_star_rating"].notna().sum())
    log["hcahps"]["hospitals_star_not_available"] = int(hospital["hcahps_star_rating"].isna().sum())
    return frame, hospital


def parse_fy2026(log: dict) -> pd.DataFrame:
    path = RAW / "fy2026_hrrp_supplemental" / "FR FY 2026.txt"
    if not path.exists():
        log["fy2026_hrrp_supplemental"] = {
            "status": "missing",
            "note": "FY 2026 supplemental file was not available. Penalty fields will be empty.",
        }
        return pd.DataFrame()

    lines = path.read_text(encoding="latin-1").splitlines()
    header = [col.strip() for col in lines[1].split("\t")]
    records = []
    skipped_short = 0
    for line in lines[2:]:
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 6:
            skipped_short += 1
            continue
        row = {header[i]: (parts[i].strip() if i < len(parts) else "") for i in range(len(header)) if header[i]}
        records.append(row)
    raw = pd.DataFrame(records)
    log["fy2026_hrrp_supplemental"] = {
        "raw_rows": int(len(raw)),
        "skipped_short_lines": skipped_short,
        "status": "loaded",
    }

    raw["facility_id"] = raw["Hospital CCN"].map(pad_ccn)
    missing_id = raw["facility_id"].isna()
    log["fy2026_hrrp_supplemental"]["dropped_missing_ccn"] = int(missing_id.sum())
    frame = raw.loc[~missing_id].copy()
    duplicate_mask = frame["facility_id"].duplicated(keep="first")
    log["fy2026_hrrp_supplemental"]["dropped_duplicate_ccn"] = int(duplicate_mask.sum())
    frame = frame.loc[~duplicate_mask].copy()

    rename = {
        "Payment adjustment factor": "payment_adjustment_factor",
        "Payment reduction percentage": "payment_reduction_pct",
        "Dual proportion": "dual_proportion",
        "Peer group assignment": "peer_group",
        "Neutrality modifier": "neutrality_modifier",
        "Number of eligible discharges for AMI": "n_ami",
        "ERR for AMI": "err_ami",
        "Peer group median ERR for AMI": "peer_median_err_ami",
        "Penalty indicator for AMI": "penalty_ami",
        "Number of eligible discharges for COPD": "n_copd",
        "ERR for COPD": "err_copd",
        "Peer group median ERR for COPD": "peer_median_err_copd",
        "Penalty indicator for COPD": "penalty_copd",
        "Number of eligible discharges for HF": "n_hf",
        "ERR for HF": "err_hf",
        "Peer group median ERR for HF": "peer_median_err_hf",
        "Penalty indicator for HF": "penalty_hf",
        "Number of eligible discharges for pneumonia": "n_pn",
        "ERR for pneumonia": "err_pn",
        "Peer group median ERR for pneumonia": "peer_median_err_pn",
        "Penalty indicator for pneumonia": "penalty_pn",
        "Number of eligible discharges for CABG": "n_cabg",
        "ERR for CABG": "err_cabg",
        "Peer group median ERR for CABG": "peer_median_err_cabg",
        "Penalty indicator for CABG": "penalty_cabg",
        "Number of eligible discharges for THA/TKA": "n_hip_knee",
        "ERR for THA/TKA": "err_hip_knee",
        "Peer group median ERR for THA/TKA": "peer_median_err_hip_knee",
        "Penalty indicator for THA/TKA": "penalty_hip_knee",
    }
    # Header cells can contain trailing spaces; match on stripped names.
    stripped = {col.strip(): col for col in frame.columns}
    selected = {"facility_id": frame["facility_id"]}
    for source, dest in rename.items():
        source_col = stripped.get(source)
        if source_col is None:
            selected[dest] = None
        else:
            selected[dest] = frame[source_col]
    out = pd.DataFrame(selected)
    numeric_cols = [
        "payment_adjustment_factor",
        "payment_reduction_pct",
        "dual_proportion",
        "peer_group",
        "neutrality_modifier",
        "n_ami",
        "err_ami",
        "peer_median_err_ami",
        "n_copd",
        "err_copd",
        "peer_median_err_copd",
        "n_hf",
        "err_hf",
        "peer_median_err_hf",
        "n_pn",
        "err_pn",
        "peer_median_err_pn",
        "n_cabg",
        "err_cabg",
        "peer_median_err_cabg",
        "n_hip_knee",
        "err_hip_knee",
        "peer_median_err_hip_knee",
    ]
    for col in numeric_cols:
        out[col] = out[col].map(to_float)
    out["peer_group"] = out["peer_group"].map(to_int)
    out["penalized"] = (out["payment_adjustment_factor"] < 1).astype("Int64")
    out.loc[out["payment_adjustment_factor"].isna(), "penalized"] = pd.NA
    log["fy2026_hrrp_supplemental"]["kept_national_rows"] = int(len(out))
    return out


def build_scorecard(
    hospitals: pd.DataFrame,
    hrrp: pd.DataFrame,
    hcahps_hospital: pd.DataFrame,
    penalties: pd.DataFrame,
) -> pd.DataFrame:
    err_wide = (
        hrrp.pivot(index="facility_id", columns="measure_id", values="excess_readmission_ratio")
        .rename(columns=lambda col: f"err_{str(col).lower()}")
        .reset_index()
    )
    n_reported = (
        hrrp.groupby("facility_id")["err_available"].sum().rename("n_measures_with_err").reset_index()
    )
    n_excess = (
        hrrp.loc[hrrp["err_available"] == 1]
        .groupby("facility_id")["err_gt_1"]
        .sum()
        .rename("n_measures_err_gt_1")
        .reset_index()
    )
    mean_err = (
        hrrp.loc[hrrp["err_available"] == 1]
        .groupby("facility_id")["excess_readmission_ratio"]
        .mean()
        .rename("mean_err")
        .reset_index()
    )
    scorecard = hospitals.merge(err_wide, on="facility_id", how="left")
    scorecard = scorecard.merge(n_reported, on="facility_id", how="left")
    scorecard = scorecard.merge(n_excess, on="facility_id", how="left")
    scorecard = scorecard.merge(mean_err, on="facility_id", how="left")
    scorecard = scorecard.merge(hcahps_hospital, on="facility_id", how="left")
    if not penalties.empty:
        penalty_cols = [
            "facility_id",
            "payment_adjustment_factor",
            "payment_reduction_pct",
            "dual_proportion",
            "peer_group",
            "penalized",
            "penalty_ami",
            "penalty_hf",
            "penalty_pn",
            "penalty_copd",
            "penalty_cabg",
            "penalty_hip_knee",
        ]
        scorecard = scorecard.merge(penalties[penalty_cols], on="facility_id", how="left")
    scorecard["n_measures_with_err"] = scorecard["n_measures_with_err"].fillna(0).astype(int)
    scorecard["n_measures_err_gt_1"] = scorecard["n_measures_err_gt_1"].fillna(0).astype(int)
    return scorecard


def write_cleaning_markdown(log: dict) -> None:
    lines = [
        "# Cleaning log",
        "",
        "This file records what the cleaning script kept, converted, or dropped.",
        "CMS labels such as `N/A`, `Not Available`, and `Too Few to Report` were converted to NULL.",
        "HRRP rows without an excess readmission ratio were kept so suppression can be counted.",
        "",
        "```json",
        json.dumps(log, indent=2),
        "```",
        "",
    ]
    CLEANING_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    footnotes = load_footnotes()
    log: dict = {
        "dfw_core_counties": list(DFW_CORE_COUNTIES),
        "join_key": "facility_id / CCN, zero-padded to 6 characters",
        "null_tokens": sorted(NULL_TOKENS),
    }

    hospitals = clean_hospitals(log)
    hrrp = clean_hrrp(footnotes, log)
    hcahps_long, hcahps_hospital = clean_hcahps(footnotes, log)
    penalties_national = parse_fy2026(log)

    hrrp_ids = set(hrrp["facility_id"])
    hospital_ids = set(hospitals["facility_id"])
    unmatched_hrrp = sorted(hrrp_ids - hospital_ids)
    log["joins"] = {
        "hrrp_facilities": len(hrrp_ids),
        "hospital_general_information_facilities": len(hospital_ids),
        "hrrp_facilities_missing_from_general_information": unmatched_hrrp,
        "note": (
            "Four HRRP Facility IDs did not match the current Hospital General Information file. "
            "Two of those names now appear under newer 67xxxx CCNs listed as Critical Access Hospitals. "
            "No crosswalk was invented; those HRRP rows stay in hrrp_measures and are left-joined."
        ),
    }

    # Add stub hospital rows for HRRP facilities missing from Hospital General Information
    # so later joins can still show the CMS name from the HRRP file.
    if unmatched_hrrp:
        stubs = (
            hrrp.loc[hrrp["facility_id"].isin(unmatched_hrrp), ["facility_id", "facility_name", "state"]]
            .drop_duplicates("facility_id")
            .copy()
        )
        stubs["address"] = None
        stubs["city"] = None
        stubs["zip_code"] = None
        stubs["county"] = None
        stubs["telephone_number"] = None
        stubs["hospital_type"] = None
        stubs["hospital_ownership"] = None
        stubs["ownership_group"] = None
        stubs["emergency_services"] = None
        stubs["hospital_overall_rating"] = None
        stubs["hospital_overall_rating_raw"] = None
        stubs["hospital_overall_rating_footnote"] = None
        stubs["dfw_core"] = 0
        stubs["in_hrrp_file"] = 1
        stub_frame = stubs[hospitals.columns].astype(hospitals.dtypes.to_dict(), errors="ignore")
        hospitals = pd.concat([hospitals, stub_frame], ignore_index=True)
        log["joins"]["stub_hospital_rows_added"] = int(len(stubs))

    hospitals.loc[hospitals["facility_id"].isin(hrrp_ids), "in_hrrp_file"] = 1

    texas_ids = set(hospitals["facility_id"]) | hrrp_ids
    if penalties_national.empty:
        penalties = penalties_national
        log["fy2026_hrrp_supplemental"]["texas_rows"] = 0
    else:
        penalties = penalties_national.loc[penalties_national["facility_id"].isin(texas_ids)].copy()
        log["fy2026_hrrp_supplemental"]["texas_rows"] = int(len(penalties))
        log["fy2026_hrrp_supplemental"]["texas_penalized"] = int((penalties["penalized"] == 1).sum())
        log["fy2026_hrrp_supplemental"]["dropped_non_texas_rows"] = int(
            len(penalties_national) - len(penalties)
        )

    log["hcahps"]["star_rows_unmatched_to_hospitals"] = int(
        (~hcahps_hospital["facility_id"].isin(set(hospitals["facility_id"]))).sum()
    )

    scorecard = build_scorecard(hospitals, hrrp, hcahps_hospital, penalties)

    if DB_PATH.exists():
        DB_PATH.unlink()
    with sqlite3.connect(DB_PATH) as conn:
        hospitals.to_sql("hospitals", conn, index=False)
        hrrp.to_sql("hrrp_measures", conn, index=False)
        hcahps_hospital.to_sql("hcahps_hospital", conn, index=False)
        hcahps_long.to_sql("hcahps_long", conn, index=False)
        if not penalties.empty:
            penalties.to_sql("hrrp_penalties", conn, index=False)
        else:
            conn.execute(
                """
                CREATE TABLE hrrp_penalties (
                    facility_id TEXT,
                    payment_adjustment_factor REAL,
                    payment_reduction_pct REAL,
                    penalized INTEGER,
                    peer_group INTEGER
                )
                """
            )
        scorecard.to_sql("hospital_scorecard", conn, index=False)
        conn.execute("CREATE INDEX idx_hospitals_id ON hospitals(facility_id)")
        conn.execute("CREATE INDEX idx_hrrp_id ON hrrp_measures(facility_id)")
        conn.execute("CREATE INDEX idx_hrrp_measure ON hrrp_measures(measure_id)")
        conn.execute("CREATE INDEX idx_hcahps_id ON hcahps_hospital(facility_id)")
        conn.execute("CREATE INDEX idx_penalty_id ON hrrp_penalties(facility_id)")
        conn.execute(
            """
            CREATE VIEW v_hrrp_analysis AS
            SELECT
                m.facility_id,
                COALESCE(h.facility_name, m.facility_name) AS facility_name,
                h.city,
                h.county,
                h.hospital_type,
                h.hospital_ownership,
                h.ownership_group,
                h.dfw_core,
                m.measure_id,
                m.measure_label,
                m.number_of_discharges,
                m.excess_readmission_ratio,
                m.predicted_readmission_rate,
                m.expected_readmission_rate,
                m.number_of_readmissions,
                m.err_available,
                m.err_gt_1,
                m.footnote,
                m.footnote_text,
                p.payment_adjustment_factor,
                p.payment_reduction_pct,
                p.penalized,
                p.peer_group,
                c.hcahps_star_rating,
                c.hcahps_response_rate_percent
            FROM hrrp_measures m
            LEFT JOIN hospitals h ON h.facility_id = m.facility_id
            LEFT JOIN hrrp_penalties p ON p.facility_id = m.facility_id
            LEFT JOIN hcahps_hospital c ON c.facility_id = m.facility_id
            """
        )

    CLEANING_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    write_cleaning_markdown(log)
    print(f"Wrote {DB_PATH.relative_to(ROOT)}")
    print(f"Wrote {CLEANING_LOG.relative_to(ROOT)}")
    print(
        "Hospitals: {h} | HRRP rows: {r} ({e} with ERR) | HCAHPS hospitals: {c} | TX penalty rows: {p}".format(
            h=len(hospitals),
            r=len(hrrp),
            e=int(hrrp["err_available"].sum()),
            c=len(hcahps_hospital),
            p=0 if penalties.empty else len(penalties),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
