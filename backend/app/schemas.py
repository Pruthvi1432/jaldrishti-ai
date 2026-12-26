from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=180)
    mobile_number: str = Field(..., pattern=r"^[6-9]\d{9}$")
    password: str = Field(..., min_length=8, max_length=128)
    village: Optional[str] = "Bhoom"
    taluka: Optional[str] = "Bhoom"
    district: Optional[str] = "Dharashiv"
    preferred_language: str = "mr"


class LoginRequest(BaseModel):
    email_or_mobile: str
    password: str


class PropertyCreateRequest(BaseModel):
    property_name: str = Field(..., min_length=2, max_length=120)
    property_type: str = Field(default="Farm")  # Home | Farm | Commercial
    village_name: str = Field(default="Bhoom", min_length=2, max_length=120)
    taluka: str = Field(default="Bhoom")
    district: str = Field(default="Dharashiv")
    gut_survey_number: Optional[str] = None
    area_acres: Optional[float] = Field(default=None, ge=0.01, le=5000)
    latitude: float = Field(..., ge=15.5, le=22.5)
    longitude: float = Field(..., ge=72.5, le=81.0)
    boundary_geojson: Optional[dict[str, Any]] = None
    existing_borewell_present: bool = False
    existing_borewell_depth_m: Optional[float] = Field(default=None, ge=0, le=500)
    existing_borewell_status: Optional[str] = None


class AssessmentCreateRequest(BaseModel):
    property_id: str
    package_tier: str = Field(default="free")  # free | standard_desk | field_ves


class PaymentOrderRequest(BaseModel):
    package_code: str = Field(..., pattern=r"^(standard_desk|field_ves)$")
    assessment_id: Optional[str] = None


class PaymentVerifyRequest(BaseModel):
    gateway_order_id: str
    gateway_payment_id: str
    gateway_signature: str


class SurveyBookingCreateRequest(BaseModel):
    property_id: str
    assessment_id: Optional[str] = None
    payment_id: Optional[str] = None
    survey_type: str = Field(default="Hydrogeological + VES")
    preferred_date: str  # YYYY-MM-DD
    field_notes: Optional[str] = None


class GisDatasetCreateRequest(BaseModel):
    dataset_name: str
    layer_type: str
    source_agency: str
    file_path: str
    crs_epsg: int = 4326
    acquisition_date: Optional[str] = None
    is_verified: bool = False
    notes: Optional[str] = None


class ObservationCreateRequest(BaseModel):
    source_agency: str
    station_code: Optional[str] = None
    village_name: str
    observation_date: Optional[str] = None
    pre_monsoon_wl_mbgl: Optional[float] = None
    post_monsoon_wl_mbgl: Optional[float] = None
    borewell_depth_m: Optional[float] = None
    yield_lpm: Optional[float] = None
    productive_label: Optional[int] = Field(default=None, ge=0, le=1)
    latitude: float
    longitude: float
    verified_by_geologist: bool = False


class AdminSurveyUpdateRequest(BaseModel):
    booking_status: str
    assigned_geologist: Optional[str] = None
    field_notes: Optional[str] = None
