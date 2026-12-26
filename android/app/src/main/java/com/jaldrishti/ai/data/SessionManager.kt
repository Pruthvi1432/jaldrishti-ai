package com.jaldrishti.ai.data

import android.content.Context

class SessionManager(context: Context) {
    private val prefs = context.getSharedPreferences("jaldrishti_prefs", Context.MODE_PRIVATE)

    fun saveSession(token: String, fullName: String) {
        prefs.edit()
            .putString("token", token)
            .putString("full_name", fullName)
            .apply()
    }

    fun saveLastPropertyId(propertyId: String) {
        prefs.edit().putString("last_property_id", propertyId).apply()
    }

    fun getLastPropertyId(): String? = prefs.getString("last_property_id", null)
    fun getToken(): String? = prefs.getString("token", null)
    fun getBearer(): String = "Bearer ${getToken().orEmpty()}"
    fun isLoggedIn(): Boolean = !getToken().isNullOrBlank()

    fun clear() {
        prefs.edit().clear().apply()
    }
}
