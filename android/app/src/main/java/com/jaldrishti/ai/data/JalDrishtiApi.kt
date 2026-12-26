package com.jaldrishti.ai.data

import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface JalDrishtiApi {
    @POST("api/v1/auth/register")
    suspend fun register(@Body body: RegisterBody): Response<AuthResponse>

    @POST("api/v1/auth/login")
    suspend fun login(@Body body: LoginBody): Response<AuthResponse>

    @GET("api/v1/auth/profile")
    suspend fun getProfile(@Header("Authorization") bearer: String): Response<ProfileResponse>

    @GET("api/v1/properties/locations/search")
    suspend fun searchLocations(@Query("q") query: String): Response<LocationSearchResponse>

    @POST("api/v1/properties")
    suspend fun createProperty(
        @Header("Authorization") bearer: String,
        @Body body: PropertyCreateBody
    ): Response<PropertyResponse>

    @POST("api/v1/assessments")
    suspend fun runAssessment(
        @Header("Authorization") bearer: String,
        @Body body: AssessmentCreateBody
    ): Response<AssessmentResponse>

    @GET("api/v1/assessments")
    suspend fun listAssessments(@Header("Authorization") bearer: String): Response<AssessmentListResponse>

    @GET("api/v1/reports/{reportId}/download")
    suspend fun downloadReport(
        @Header("Authorization") bearer: String,
        @Path("reportId") reportId: String
    ): Response<ResponseBody>

    @POST("api/v1/payments/orders")
    suspend fun createPaymentOrder(
        @Header("Authorization") bearer: String,
        @Body body: PaymentOrderBody
    ): Response<PaymentOrderResponse>

    @POST("api/v1/surveys")
    suspend fun bookSurvey(
        @Header("Authorization") bearer: String,
        @Body body: SurveyBookingBody
    ): Response<SurveyBookingResponse>
}
