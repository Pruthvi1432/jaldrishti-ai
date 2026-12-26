package com.jaldrishti.ai.ui

import android.content.Intent
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import com.jaldrishti.ai.data.RetrofitClient
import com.jaldrishti.ai.data.SessionManager
import com.jaldrishti.ai.databinding.FragmentProfileBinding
import kotlinx.coroutines.launch

class ProfileFragment : Fragment() {
    private var _binding: FragmentProfileBinding? = null
    private val binding get() = _binding!!
    private lateinit var session: SessionManager

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentProfileBinding.inflate(inflater, container, false)
        session = SessionManager(requireContext())
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        lifecycleScope.launch {
            val res = RetrofitClient.api.getProfile(session.getBearer())
            val p = res.body()
            if (p != null) {
                binding.tvProfileInfo.text = buildString {
                    appendLine("Name: ${p.fullName}")
                    appendLine("Mobile: ${p.mobileNumber}")
                    appendLine("Email: ${p.email}")
                    appendLine("Location: ${p.village}, ${p.taluka}, ${p.district}")
                    appendLine("Role: ${p.role}")
                }
            }
        }

        binding.btnLogout.setOnClickListener {
            session.clear()
            startActivity(Intent(requireContext(), AuthActivity::class.java))
            requireActivity().finish()
        }
    }

    override fun onDestroyView() { super.onDestroyView(); _binding = null }
}
