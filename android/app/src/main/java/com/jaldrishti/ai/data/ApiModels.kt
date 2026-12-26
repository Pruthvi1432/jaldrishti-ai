package com.jaldrishti.ai.data

import com.google.gson.annotations.SerializedName

data class RegisterBody(
    @SerializedName("full_name") val fullName: String,
    val email: String,
    @SerializedName("mobile_number") val mobileNumber: String,
    val password: String,
    val village: String = "Bhoom"
)

data class LoginBody(
    @SerializedName("email_or_mobile") val emailOrMobile: String,
    val password: String
)

data class UserInfo(
    val id: String,
    @SerializedName("customer_id") val customerId: String,
    val email: String,
    @SerializedName("mobile_number") val mobileNumber: String,
    val role: String,
    @SerializedName("full_name") val fullName: String
)

data class AuthResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    val user: UserInfo
)

data class LocationItem(
    val id: Int,
    @SerializedName("village_name") val villageName: String,
    val taluka: String,
    val district: String,
    val latitude: Double,
    val longitude: Double
)

data class LocationSearchResponse(val items: List<LocationItem>)

data class PropertyCreateBody(
    @SerializedName("property_name") val propertyName: String,
    @SerializedName("property_type") val propertyType: String = "Farm",
    @SerializedName("village_name") val villageName: String,
    @SerializedName("gut_survey_number") val gutSurveyNumber: String?,
    val latitude: Double,
    val longitude: Double
)

data class PropertyResponse(
    val id: String,
    @SerializedName("property_name") val propertyName: String,
    @SerializedName("village_name") val villageName: String,
    val latitude: Double,
    val longitude: Double
)

data class AssessmentCreateBody(
    @SerializedName("property_id") val propertyId: String,
    @SerializedName("package_tier") val packageTier: String = "free"
)

data class CandidatePoint(
    val label: String,
    val latitude: Double,
    val longitude: Double,
    val note: String
)

data class AssessmentDetail(
    @SerializedName("potential_class") val potentialClass: String,
    @SerializedName("gis_score") val gisScore: Double?,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("candidate_points") val candidatePoints: List<CandidatePoint>,
    @SerializedName("missing_datasets") val missingDatasets: List<String>,
    val limitations: List<String>,
    val recommendations: List<String>
)

data class AssessmentResponse(
    @SerializedName("assessment_id") val assessmentId: String,
    @SerializedName("report_id") val reportId: String,
    @SerializedName("report_number") val reportNumber: String,
    val result: AssessmentDetail
)

data class AssessmentListItem(
    val id: String,
    @SerializedName("property_name") val propertyName: String,
    @SerializedName("village_name") val villageName: String,
    @SerializedName("potential_class") val potentialClass: String,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("report_id") val reportId: String?,
    @SerializedName("report_number") val reportNumber: String?,
    @SerializedName("created_at") val createdAt: String
)

data class AssessmentListResponse(val items: List<AssessmentListItem>)

data class PaymentOrderBody(
    @SerializedName("package_code") val packageCode: String,
    @SerializedName("assessment_id") val assessmentId: String? = null
)

data class PaymentOrderResponse(
    @SerializedName("payment_record_id") val paymentRecordId: String,
    @SerializedName("gateway_order_id") val gatewayOrderId: String,
    @SerializedName("amount_inr") val amountInr: Double,
    val mode: String
)

data class SurveyBookingBody(
    @SerializedName("property_id") val propertyId: String,
    @SerializedName("survey_type") val surveyType: String = "Hydrogeological + VES",
    @SerializedName("preferred_date") val preferredDate: String,
    @SerializedName("field_notes") val fieldNotes: String?
)

data class SurveyBookingResponse(
    @SerializedName("booking_id") val bookingId: String,
    @SerializedName("booking_status") val bookingStatus: String,
    @SerializedName("preferred_date") val preferredDate: String
)

data class ProfileResponse(
    @SerializedName("full_name") val fullName: String,
    val email: String,
    @SerializedName("mobile_number") val mobileNumber: String,
    val village: String?,
    val taluka: String?,
    val district: String?,
    val role: String
)
