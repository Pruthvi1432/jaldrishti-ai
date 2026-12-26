package com.jaldrishti.ai.ui

import android.content.Intent
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.jaldrishti.ai.data.LoginBody
import com.jaldrishti.ai.data.RegisterBody
import com.jaldrishti.ai.data.RetrofitClient
import com.jaldrishti.ai.data.SessionManager
import com.jaldrishti.ai.databinding.ActivityAuthBinding
import kotlinx.coroutines.launch

class AuthActivity : AppCompatActivity() {
    private lateinit var binding: ActivityAuthBinding
    private lateinit var session: SessionManager
    private var isRegisterMode = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        session = SessionManager(this)
        if (session.isLoggedIn()) {
            startActivity(Intent(this, MainActivity::class.java))
            finish()
            return
        }

        binding = ActivityAuthBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.btnModeLogin.setOnClickListener {
            isRegisterMode = false
            binding.registerFields.visibility = View.GONE
        }
        binding.btnModeRegister.setOnClickListener {
            isRegisterMode = true
            binding.registerFields.visibility = View.VISIBLE
        }

        binding.btnAuthSubmit.setOnClickListener { submitAuth() }
    }

    private fun submitAuth() {
        val email = binding.etEmail.text.toString().trim()
        val pass = binding.etPassword.text.toString()
        binding.tvAuthError.text = ""

        lifecycleScope.launch {
            try {
                val res = if (isRegisterMode) {
                    RetrofitClient.api.register(
                        RegisterBody(
                            fullName = binding.etFullName.text.toString().trim(),
                            email = email,
                            mobileNumber = binding.etMobile.text.toString().trim(),
                            password = pass,
                            village = binding.etVillage.text.toString().trim().ifEmpty { "Bhoom" }
                        )
                    )
                } else {
                    RetrofitClient.api.login(LoginBody(emailOrMobile = email, password = pass))
                }

                if (res.isSuccessful && res.body() != null) {
                    val body = res.body()!!
                    session.saveSession(body.accessToken, body.user.fullName)
                    startActivity(Intent(this@AuthActivity, MainActivity::class.java))
                    finish()
                } else {
                    binding.tvAuthError.text = "Auth failed (${res.code()}). Check details."
                }
            } catch (e: Exception) {
                binding.tvAuthError.text = "Network error: ${e.localizedMessage}"
            }
        }
    }
}
