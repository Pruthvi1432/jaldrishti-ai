"""
PDF SITE ASSESSMENT REPORT GENERATOR (REPORTLAB)
------------------------------------------------
Generates downloadable PDF reports containing customer/property details,
a drawn property boundary + VES candidate map schematic, classification,
geological context, missing-data transparency, and preliminary disclaimer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _build_property_schematic(prop: dict[str, Any], candidate_points: list[dict[str, Any]]) -> Drawing:
    """Render a crisp vector schematic of property pin, drawn boundary, and VES targets."""
    w, h = 170 * mm, 56 * mm
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, fillColor=colors.HexColor("#f8fafc"), strokeColor=colors.HexColor("#cbd5e1"), strokeWidth=0.8))

    lat0 = float(prop["latitude"])
    lon0 = float(prop["longitude"])
    all_pts = [(lon0, lat0)]
    for cp in candidate_points:
        all_pts.append((float(cp["longitude"]), float(cp["latitude"])))

    ring = []
    if prop.get("boundary_geojson"):
        try:
            gj = json.loads(prop["boundary_geojson"])
            if gj.get("type") == "Polygon":
                ring = [(float(p[0]), float(p[1])) for p in gj["coordinates"][0]]
                all_pts.extend(ring)
        except Exception:
            pass

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 0.0008)
    span_y = max(max_y - min_y, 0.0008)

    pad = 12 * mm
    def to_xy(px: float, py: float) -> tuple[float, float]:
        nx = pad + ((px - min_x) / span_x) * (w - 2 * pad)
        ny = pad + ((py - min_y) / span_y) * (h - 2 * pad)
        return nx, ny

    if len(ring) >= 3:
        flat = []
        for rx, ry in ring:
            sx, sy = to_xy(rx, ry)
            flat.extend([sx, sy])
        d.add(Polygon(flat, fillColor=colors.HexColor("#dbeafe"), strokeColor=colors.HexColor("#1d4ed8"), strokeWidth=1.2))

    # Property pin
    px, py = to_xy(lon0, lat0)
    d.add(Circle(px, py, 4, fillColor=colors.HexColor("#dc2626"), strokeColor=colors.white, strokeWidth=1))
    d.add(String(px + 6, py + 2, "Property Pin", fontSize=7.5, fillColor=colors.HexColor("#0f172a")))

    # VES target points
    for cp in candidate_points:
        vx, vy = to_xy(float(cp["longitude"]), float(cp["latitude"]))
        d.add(Circle(vx, vy, 3.5, fillColor=colors.HexColor("#0f766e"), strokeColor=colors.white, strokeWidth=0.8))
        d.add(String(vx + 5, vy - 6, str(cp.get("label", "VES")), fontSize=7, fillColor=colors.HexColor("#0f766e")))

    d.add(String(4 * mm, h - 5 * mm, f"Property Spatial Schematic (WGS84 Center: {lat0:.5f} N, {lon0:.5f} E)", fontSize=7.5, fillColor=colors.HexColor("#334155")))
    return d


def generate_assessment_pdf(
    out_path: Path,
    report_number: str,
    customer: dict[str, Any],
    prop: dict[str, Any],
    assessment: dict[str, Any],
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("JTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0b2942"), spaceAfter=4)
    h2_s = ParagraphStyle("JH2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0f4c75"), spaceBefore=8, spaceAfter=4)
    small_s = ParagraphStyle("JSmall", parent=styles["BodyText"], fontSize=8.5, leading=11)
    warn_s = ParagraphStyle("JWarn", parent=styles["BodyText"], fontSize=8.5, leading=11, textColor=colors.HexColor("#7f1d1d"))

    factors = json.loads(assessment["factors_json"])
    candidates = json.loads(assessment["candidate_points_json"])
    missing = json.loads(assessment["missing_datasets_json"])
    limitations = json.loads(assessment["limitations_json"])
    recs = json.loads(assessment["recommendations_json"])

    story = [
        Paragraph("JalDrishti AI – Preliminary Borewell Site Assessment Report", title_s),
        Paragraph(f"<b>Platform Founder:</b> Pruthviraj Ramesh Ware | <b>Report No:</b> {xml_escape(report_number)} | <b>Date:</b> {xml_escape(assessment['created_at'][:10])} | <b>Study Area:</b> {xml_escape(prop['village_name'])}, {xml_escape(prop['taluka'])}, {xml_escape(prop['district'])}", small_s),
        Spacer(1, 5),
    ]

    disclaimer = (
        "<b>MANDATORY PRELIMINARY ASSESSMENT DISCLAIMER:</b> Satellite imagery and Google Earth Pro CANNOT directly detect "
        "underground water. This report is a preliminary desk assessment based on available geological, topographic, and hydrological inputs. "
        "JalDrishti AI does NOT guarantee borewell water availability or yield. Field verification and geophysical resistivity testing (VES/ERT) "
        "by a qualified hydrogeologist are required before drilling."
    )
    warn_tbl = Table([[Paragraph(disclaimer, warn_s)]], colWidths=[176 * mm])
    warn_tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")), ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#dc2626")), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7)]))
    story.extend([warn_tbl, Spacer(1, 6)])

    story.append(Paragraph("1. Customer & Property Information", h2_s))
    t1 = Table(
        [
            ["Customer Name", customer["full_name"], "Property Name", prop["property_name"]],
            ["Village / Taluka", f"{prop['village_name']}, {prop['taluka']}", "Property Type", prop["property_type"]],
            ["Gut / Survey No.", prop.get("gut_survey_number") or "Not provided", "Coordinates", f"{prop['latitude']:.6f} N, {prop['longitude']:.6f} E"],
            ["Potential Class", assessment["potential_class"], "Confidence Level", assessment["confidence_level"]],
            ["GIS Score", f"{assessment['gis_score']}" if assessment["gis_score"] is not None else "N/A (Missing Rasters)", "ML Model", assessment.get("model_version") or "Not Trained"],
        ],
        colWidths=[34 * mm, 54 * mm, 34 * mm, 54 * mm],
    )
    t1.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")), ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f1f5f9")), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"), ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story.append(t1)

    story.append(Paragraph("2. Property Location & Candidate VES Survey Points", h2_s))
    story.append(_build_property_schematic(prop, candidates))
    story.append(Spacer(1, 4))

    ves_rows = [["Station", "Latitude", "Longitude", "Guidance"]]
    for cp in candidates:
        ves_rows.append([str(cp["label"]), f"{cp['latitude']:.6f}", f"{cp['longitude']:.6f}", str(cp["note"])])
    t_ves = Table(ves_rows, colWidths=[28 * mm, 28 * mm, 28 * mm, 92 * mm])
    t_ves.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f4c75")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story.append(t_ves)

    story.append(Paragraph("3. Geological & Hydrogeological Parameters Observed", h2_s))
    f_rows = [
        ["Parameter", "Measured / Available Value"],
        ["Aquifer Setting", str(factors.get("aquifer_setting"))],
        ["Elevation (SRTM DEM)", f"{factors['elevation_m_asl']} m ASL" if factors.get("elevation_m_asl") is not None else "Missing SRTM DEM layer"],
        ["Slope", f"{factors['slope_degrees']} deg" if factors.get("slope_degrees") is not None else "Missing Slope raster"],
        ["NDVI (Sentinel-2)", f"{factors['ndvi']}" if factors.get("ndvi") is not None else "Missing Sentinel-2 B4/B8"],
        ["Real GSDA/CGWB Wells <=5 km", str(factors.get("nearby_real_observations_within_5km", 0))],
    ]
    tf = Table(f_rows, colWidths=[58 * mm, 118 * mm])
    tf.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story.append(tf)

    if missing:
        story.append(Paragraph("4. Missing Official Datasets (Not Fabricated)", h2_s))
        for m in missing:
            story.append(Paragraph(f"• {xml_escape(str(m))}", small_s))

    story.append(Paragraph("5. Recommendations & Limitations", h2_s))
    for r in recs:
        story.append(Paragraph(f"• {xml_escape(str(r))}", small_s))
    for l in limitations:
        story.append(Paragraph(f"• [Limitation] {xml_escape(str(l))}", small_s))

    doc.build(story)
    return out_path
