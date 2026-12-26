package com.jaldrishti.ai.ui

import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import com.jaldrishti.ai.data.PaymentOrderBody
import com.jaldrishti.ai.data.RetrofitClient
import com.jaldrishti.ai.data.SessionManager
import com.jaldrishti.ai.data.SurveyBookingBody
import com.jaldrishti.ai.databinding.FragmentSurveyBookingBinding
import kotlinx.coroutines.launch

class SurveyBookingFragment : Fragment() {
    private var _binding: FragmentSurveyBookingBinding? = null
    private val binding get() = _binding!!
    private lateinit var session: SessionManager

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentSurveyBookingBinding.inflate(inflater, container, false)
        session = SessionManager(requireContext())
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        binding.btnCreateOrder.setOnClickListener {
            lifecycleScope.launch {
                val res = RetrofitClient.api.createPaymentOrder(
                    session.getBearer(),
                    PaymentOrderBody(packageCode = "field_ves")
                )
                val body = res.body()
                binding.tvSurveyStatus.text = if (body != null) {
                    "Razorpay Order Created: ${body.gatewayOrderId} (₹${body.amountInr}, mode=${body.mode})"
                } else {
                    "Failed to create payment order."
                }
            }
        }

        binding.btnBookSurvey.setOnClickListener {
            val propId = session.getLastPropertyId()
            if (propId.isNullOrBlank()) {
                binding.tvSurveyStatus.text = "Please mark and save a property on the Map tab first."
                return@setOnClickListener
            }
            lifecycleScope.launch {
                val res = RetrofitClient.api.bookSurvey(
                    session.getBearer(),
                    SurveyBookingBody(
                        propertyId = propId,
                        preferredDate = binding.etSurveyDate.text.toString().trim(),
                        fieldNotes = binding.etSurveyNotes.text.toString().trim()
                    )
                )
                val body = res.body()
                binding.tvSurveyStatus.text = if (body != null) {
                    "Field Survey Booked! ID: ${body.bookingId.take(8)} | Status: ${body.bookingStatus} | Date: ${body.preferredDate}"
                } else {
                    "Survey booking failed (${res.code()})."
                }
            }
        }
    }

    override fun onDestroyView() { super.onDestroyView(); _binding = null }
}
