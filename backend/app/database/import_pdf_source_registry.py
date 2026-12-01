"""Import the 54-row Bengaluru SpandanaTV source registry catalogue.

The PDF is a review catalogue, not a blanket scraping licence.  Records are
therefore imported with their original IDs and metadata, but remain disabled
unless a separate permission record is approved.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select

from app.database.models import Source, SourcePermission
from app.database.session import SessionLocal


ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "config" / "sources" / "bengaluru_sources.json"

IDS = (
    [f"GOV-{i:02d}" for i in range(1, 8)]
    + [f"CIV-{i:02d}" for i in range(1, 6)]
    + [f"POL-{i:02d}" for i in range(1, 6)]
    + [f"CRT-{i:02d}" for i in range(1, 5)]
    + [f"TRN-{i:02d}" for i in range(1, 6)]
    + [f"UTL-{i:02d}" for i in range(1, 4)]
    + [f"ENV-{i:02d}" for i in range(1, 7)]
    + [f"HLT-{i:02d}" for i in range(1, 3)]
    + [f"PLN-{i:02d}" for i in range(1, 4)]
    + [f"EDU-{i:02d}" for i in range(1, 4)]
    + ["ELE-01", "LEG-01", "EMG-01", "TND-01", "REG-01", "DATA-01", "MED-01", "COM-01", "AUD-01", "AUD-02", "AUD-03"]
)

OWNERS = [
    "Greater Bengaluru Authority (GBA)", "Greater Bengaluru Authority (GBA)", "Bengaluru Urban District Administration",
    "Karnataka Information and Public Relations Department - Karnataka Varthe", "Karnataka e-Gazette / Government Press",
    "Integrated Government Online Directory (IGOD)", "Open Government Data Platform India",
    "GBA / Bengaluru City Corporations", "GBA SAHAAYA public grievance service", "GBA Road History / mobility project services",
    "GBA / BBMP Solid Waste Management portal", "GBA lakes and parks monitoring links",
    "Karnataka State Police - citizen portal", "Karnataka Police FIR search", "Bengaluru City Police",
    "Bengaluru Traffic Police", "Bengaluru Traffic Police ASTraM app", "Bengaluru Urban District Courts",
    "Bengaluru Rural District Court", "eCourts Services - district and taluka courts", "Karnataka High Court eCourts services",
    "Bangalore Metro Rail Corporation Limited (BMRCL)", "Bengaluru Metropolitan Transport Corporation (BMTC)", "South Western Railway",
    "Kempegowda International Airport Bengaluru / BIAL", "K-RIDE", "Bangalore Water Supply and Sewerage Board (BWSSB)",
    "Bangalore Electricity Supply Company (BESCOM)", "Karnataka Power Transmission Corporation Limited (KPTCL)",
    "Karnataka State Pollution Control Board (KSPCB)", "Central Pollution Control Board AQI portal",
    "Central Pollution Control Board station directory", "Karnataka State Natural Disaster Monitoring Centre (KSNDMC)",
    "India Meteorological Department - Bengaluru", "NDMA SACHET alert portal", "GBA/BBMP Health Department",
    "Bengaluru Urban District Health Department", "Bangalore Development Authority (BDA)", "Directorate of Town and Country Planning",
    "Bengaluru Metropolitan Region Development Authority (BMRDA)", "Karnataka School Education Department", "Department of Pre-University Education",
    "Karnataka Examinations Authority (KEA)", "Chief Electoral Officer, Karnataka", "Karnataka Legislature",
    "Karnataka Fire and Emergency Services", "Karnataka Public Procurement / e-Procurement", "Karnataka RERA",
    "OpenCity Bengaluru datasets", "Licensed news agencies and publishers", "Verified resident welfare, market and professional associations",
    "Spandana TV YouTube channel and YouTube Studio analytics", "Spandana subscriber preference and feedback form", "Spandana subscriber submissions (text/photo/video)",
]

URLS = [
    "https://www.bbmp.gov.in/", "https://bbmp.gov.in/maps/", "https://bengaluruurban.nic.in/en/", "https://varthe.karnataka.gov.in/", "https://gazette.karnataka.gov.in/", "https://igod.gov.in/sg/KA/categories", "https://www.data.gov.in/",
    "https://www.bbmp.gov.in/", "https://www.bbmp.gov.in/", "https://www.bbmp.gov.in/", "https://apps.bbmpgov.in/SWM/Home/Forms/Home.aspx", "https://www.bbmp.gov.in/",
    "https://ksp.karnataka.gov.in/", "https://ksp.karnataka.gov.in/firsearch/en", "https://bengaluruurban.nic.in/en/department/police-department/", "https://btp.karnataka.gov.in/", "https://play.google.com/store/apps/details?id=com.BTPASTraM",
    "https://bengaluru.dcourts.gov.in/", "https://bengalururural.dcourts.gov.in/", "https://services.ecourts.gov.in/", "https://hcservices.ecourts.gov.in/ecourtindiaHC/index_highcourt.php?dist_cd=1&stateNm=Karnataka&state_cd=3",
    "https://english.bmrc.co.in/", "https://mybmtc.karnataka.gov.in/english", "https://swr.indianrailways.gov.in/", "https://www.bengaluruairport.com/", "https://kride.in/",
    "https://mybwssb.org/", "https://www.bescom.co.in/", "https://kptcl.karnataka.gov.in/", "https://kspcb.karnataka.gov.in/", "https://airquality.cpcb.gov.in/AQI_India/", "https://app.cpcbccr.com/ccr_docs/caaqms_list_All_India.pdf", "https://ksndmc.org/", "https://mausam.imd.gov.in/bengaluru/", "https://sachet.ndma.gov.in/",
    "https://site.bbmp.gov.in/departmentwebsites/Health/", "https://bengaluruurban.nic.in/en/department/health/", "https://bdakarnataka.in/", "https://www.dtcp.gov.in/en/node/74", "https://bmrda.karnataka.gov.in/", "https://schooleducation.karnataka.gov.in/", "https://pue.karnataka.gov.in/", "https://cetonline.karnataka.gov.in/kea/", "https://ceo.karnataka.gov.in/", "https://kla.kar.nic.in/", "https://ksfes.karnataka.gov.in/", "https://eproc.karnataka.gov.in/", "https://rera.karnataka.gov.in/", "https://data.opencity.in/group/bengaluru", None, None, "https://www.youtube.com/", None, None,
]

BEATS = [
    "Civic government; orders; services", "Geography and ward boundaries", "District administration; notices; schemes", "State government announcements", "Gazette notifications and legal notices", "Official directory and department discovery", "Open government datasets", "Civic notifications, circulars, tenders and resolutions", "Civic complaints and service requests", "Road works and mobility projects", "Waste, sanitation and ward operations", "Lakes, parks and urban green space", "Police services and public updates", "FIRs", "Police releases and district police contacts", "Traffic advisories and closures", "Traffic conditions and alerts", "District and subordinate courts", "District and subordinate courts", "Case status, cause lists, orders and judgments", "High Court case status, orders and cause lists", "Metro service, projects and media releases", "City bus routes and service announcements", "Railway notices and passenger services", "Airport passenger information", "Suburban rail and major transport projects", "Water, sewerage and supply advisories", "Electricity service and outage notices", "Transmission and planned works", "Air, water, noise and pollution notices", "Air quality index", "Monitoring-station metadata", "Weather, rainfall and disaster monitoring", "Weather forecasts and warnings", "Public disaster alerts", "Public health and municipal hospitals", "District health announcements", "Planning, land and development notices", "Approved plans and planning records", "Regional planning and projects", "School education notices", "PU education and examinations", "Entrance examinations and admissions", "Electoral rolls and election notices", "Assembly proceedings, questions and documents", "Fire and rescue advisories", "Public tenders and awards", "Real-estate project and regulatory notices", "Open-data discovery and civic datasets", "News discovery and cross-checking", "Community and sector updates", "Channel publishing and aggregate audience signals", "Interests, areas, language and digest settings", "Community tips and eyewitness leads",
]


def records() -> list[dict]:
    if not (len(IDS) == len(OWNERS) == len(URLS) == len(BEATS) == 54):
        raise RuntimeError(f"PDF registry reconstruction length mismatch: {len(IDS)}, {len(OWNERS)}, {len(URLS)}, {len(BEATS)}")
    output = []
    for idx, (source_id, owner, url, beat) in enumerate(zip(IDS, OWNERS, URLS, BEATS)):
        category = source_id.split("-", 1)[0]
        permission = "RED" if source_id in {"POL-02", "TRN-05", "AUD-02"} else "AMBER"
        reliability = "C" if category in {"COM", "AUD"} else "B" if category in {"DATA", "MED"} else "A"
        coverage = "Bengaluru Urban district; source jurisdiction applies"
        if source_id == "POL-02":
            coverage = "Available FIRs by jurisdiction/station; coverage may be incomplete"
        if source_id == "CRT-02":
            coverage = "Bengaluru Rural district only"
        if source_id == "PLN-03":
            coverage = "Bengaluru Metropolitan Region beyond corporation limits"
        if source_id in {"MED-01", "COM-01", "AUD-02", "AUD-03"}:
            coverage = "Permission- or user-selected Bengaluru coverage only"
        method = "RSS/Atom or authorized API; otherwise manual review"
        if source_id in {"GOV-05", "CIV-05", "CRT-01", "CRT-02", "CRT-03", "CRT-04", "ENV-02", "ENV-03"}:
            method = "Official PDF/document extraction or authorized download"
        if source_id in {"POL-02", "AUD-01"}:
            method = "Authorized interface only; no bulk scraping"
        output.append({"source_id": source_id, "owner": owner, "official_url": url, "beat": beat, "geographical_coverage": coverage, "collection_method": method, "recommended_frequency": "Hourly for approved alerts/feeds; otherwise daily or manual per registry", "permission_class": permission, "reliability_tier": reliability, "editor_assignment": "Assign according to source beat; human editor required for sensitive items", "intended_usage": "Discovery metadata, factual notices and original-source attribution only", "sensitivity_notes": "Follow the PDF rule: public availability is not permission; protect personal data, verify locality and require editorial/legal review for sensitive material."})
    return output


def main() -> None:
    data = records()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    created = updated = 0
    with SessionLocal.begin() as db:
        for item in data:
            source = db.scalar(select(Source).where(Source.registry_source_id == item["source_id"]))
            if source is None and item["official_url"]:
                # Shared URLs (for example BBMP/GBA portals) still represent
                # separate PDF records and must retain separate registry IDs.
                source = db.scalar(select(Source).where(Source.website_url == item["official_url"], Source.registry_source_id.is_(None)))
            if source is None:
                source = Source(name=f"{item['source_id']} · {item['owner']}", source_type="government", website_url=item["official_url"], active=False, language="und", registry_category="pdf_registry", configured_method="manual_review", validation_status="registry_imported", coverage=item["geographical_coverage"], directory_reference="Bengaluru_SpandanaTV_Source_Registry.pdf")
                db.add(source)
                db.flush()
                created += 1
            else:
                updated += 1
            source.registry_source_id = item["source_id"]
            source.registry_owner = item["owner"]
            source.registry_beat = item["beat"]
            source.registry_coverage = item["geographical_coverage"]
            source.collection_method = item["collection_method"]
            source.recommended_frequency = item["recommended_frequency"]
            source.permission_class = item["permission_class"]
            source.reliability_tier = item["reliability_tier"]
            source.editor_assignment = item["editor_assignment"]
            source.intended_usage = item["intended_usage"]
            source.sensitivity_notes = item["sensitivity_notes"]
            source.permission_note = "Imported from PDF catalogue. Access status is a review flag, not legal clearance."
            permission = db.scalar(select(SourcePermission).where(SourcePermission.source_id == source.id))
            if permission is None:
                db.add(SourcePermission(source_id=source.id, status="pending_review"))
            source.active = False
            # Make the registry ID and permission visible to the next row in
            # the same transaction; several PDF records intentionally share a
            # portal URL but must never share a SourcePermission row.
            db.flush()
    print(json.dumps({"records": len(data), "created": created, "updated": updated, "output": str(OUTPUT)}))


if __name__ == "__main__":
    main()
