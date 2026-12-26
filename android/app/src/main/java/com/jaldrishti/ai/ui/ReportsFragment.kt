package com.jaldrishti.ai.ui

import android.content.Intent
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.core.content.FileProvider
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.jaldrishti.ai.data.AssessmentListItem
import com.jaldrishti.ai.data.RetrofitClient
import com.jaldrishti.ai.data.SessionManager
import com.jaldrishti.ai.databinding.FragmentReportsBinding
import com.jaldrishti.ai.databinding.ItemAssessmentReportBinding
import kotlinx.coroutines.launch
import java.io.File

class ReportsFragment : Fragment() {
    private var _binding: FragmentReportsBinding? = null
    private val binding get() = _binding!!
    private lateinit var session: SessionManager

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        _binding = FragmentReportsBinding.inflate(inflater, container, false)
        session = SessionManager(requireContext())
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        binding.rvReports.layoutManager = LinearLayoutManager(requireContext())
        binding.btnRefreshReports.setOnClickListener { loadReports() }
        loadReports()
    }

    private fun loadReports() {
        lifecycleScope.launch {
            val res = RetrofitClient.api.listAssessments(session.getBearer())
            val items = res.body()?.items ?: emptyList()
            binding.rvReports.adapter = ReportsAdapter(items) { item ->
                val rid = item.reportId ?: return@ReportsAdapter
                lifecycleScope.launch {
                    val pdfRes = RetrofitClient.api.downloadReport(session.getBearer(), rid)
                    val bytes = pdfRes.body()?.bytes() ?: return@launch
                    val dir = File(requireContext().cacheDir, "reports").apply { mkdirs() }
                    val file = File(dir, "${item.reportNumber ?: rid}.pdf")
                    file.writeBytes(bytes)
                    val uri = FileProvider.getUriForFile(requireContext(), "${requireContext().packageName}.fileprovider", file)
                    startActivity(Intent(Intent.ACTION_VIEW).apply {
                        setDataAndType(uri, "application/pdf")
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    })
                }
            }
        }
    }

    override fun onDestroyView() { super.onDestroyView(); _binding = null }

    private class ReportsAdapter(
        private val items: List<AssessmentListItem>,
        private val onDownload: (AssessmentListItem) -> Unit
    ) : RecyclerView.Adapter<ReportsAdapter.VH>() {
        class VH(val b: ItemAssessmentReportBinding) : RecyclerView.ViewHolder(b.root)
        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH =
            VH(ItemAssessmentReportBinding.inflate(LayoutInflater.from(parent.context), parent, false))
        override fun getItemCount(): Int = items.size
        override fun onBindViewHolder(holder: VH, position: Int) {
            val item = items[position]
            holder.b.tvItemTitle.text = "${item.propertyName} (${item.villageName})"
            holder.b.tvItemDetails.text = "${item.potentialClass} | ${item.confidenceLevel} | ${item.createdAt.take(10)}"
            holder.b.btnItemDownload.setOnClickListener { onDownload(item) }
        }
    }
}
