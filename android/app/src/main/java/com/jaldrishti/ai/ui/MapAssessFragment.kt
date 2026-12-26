package com.jaldrishti.ai.ui

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.fragment.app.Fragment
import androidx.lifecycle.lifecycleScope
import com.jaldrishti.ai.data.AssessmentCreateBody
import com.jaldrishti.ai.data.PropertyCreateBody
import com.jaldrishti.ai.data.RetrofitClient
import com.jaldrishti.ai.data.SessionManager
import com.jaldrishti.ai.databinding.FragmentMapAssessBinding
import kotlinx.coroutines.launch
import org.osmdroid.config.Configuration
import org.osmdroid.events.MapEventsReceiver
import org.osmdroid.tileprovider.tilesource.OnlineTileSourceBase
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.util.MapTileIndex
import org.osmdroid.views.overlay.MapEventsOverlay
import org.osmdroid.views.overlay.Marker
import java.io.File

class MapAssessFragment : Fragment() {
    private var _binding: FragmentMapAssessBinding? = null
    private val binding get() = _binding!!
    private lateinit var session: SessionManager
    private var selectedLat = 18.4603
    private var selectedLon = 75.6612
    private var pinMarker: Marker? = null
    private var useSatellite = true
    private var latestReportId: String? = null
    private var latestReportNo: String? = null

    private val esriBaseUrl = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/"

    private val esriSatSource = object : OnlineTileSourceBase(
        "EsriWorldImagery", 0, 19, 256, ".jpg",
        arrayOf(esriBaseUrl)
    ) {
        override fun getTileURLString(pMapTileIndex: Long): String {
            return esriBaseUrl + MapTileIndex.getZoom(pMapTileIndex) + "/" +
                MapTileIndex.getY(pMapTileIndex) + "/" + MapTileIndex.getX(pMapTileIndex)
        }
    }

    private val locPermLauncher = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) centerOnDeviceGps()
    }

    override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View {
        Configuration.getInstance().userAgentValue = requireContext().packageName
        _binding = FragmentMapAssessBinding.inflate(inflater, container, false)
        session = SessionManager(requireContext())
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        setupMap()
        binding.btnToggleLayer.setOnClickListener {
            useSatellite = !useSatellite
            binding.osmMap.setTileSource(if (useSatellite) esriSatSource else TileSourceFactory.MAPNIK)
        }
        binding.btnUseGps.setOnClickListener {
            if (ContextCompat.checkSelfPermission(requireContext(), Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                centerOnDeviceGps()
            } else {
                locPermLauncher.launch(Manifest.permission.ACCESS_FINE_LOCATION)
            }
        }
        binding.btnSearchLocation.setOnClickListener { searchVillage() }
        binding.btnRunAssessment.setOnClickListener { saveAndAssess() }
        binding.btnDownloadLatestPdf.setOnClickListener { downloadPdf() }
    }

    private fun setupMap() {
        val map = binding.osmMap
        map.setTileSource(esriSatSource)
        map.setMultiTouchControls(true)
        map.controller.setZoom(15.0)
        val bhoom = GeoPoint(selectedLat, selectedLon)
        map.controller.setCenter(bhoom)

        pinMarker = Marker(map).apply {
            position = bhoom
            title = "Selected Home / Farm"
            setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
        }
        map.overlays.add(pinMarker)

        val receiver = object : MapEventsReceiver {
            override fun singleTapConfirmedHelper(p: GeoPoint): Boolean {
                updateSelectedPoint(p.latitude, p.longitude)
                return true
            }
            override fun longPressHelper(p: GeoPoint): Boolean = false
        }
        map.overlays.add(0, MapEventsOverlay(receiver))
    }

    private fun updateSelectedPoint(lat: Double, lon: Double) {
        selectedLat = lat
        selectedLon = lon
        val pt = GeoPoint(lat, lon)
        pinMarker?.position = pt
        binding.osmMap.invalidate()
        binding.tvSelectedCoords.text = "Pin: ${"%.6f".format(lat)}, ${"%.6f".format(lon)}"
    }

    private fun centerOnDeviceGps() {
        val lm = requireContext().getSystemService(LocationManager::class.java)
        try {
            val loc = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER)
                ?: lm.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
            if (loc != null) {
                updateSelectedPoint(loc.latitude, loc.longitude)
                binding.osmMap.controller.animateTo(GeoPoint(loc.latitude, loc.longitude))
            } else {
                Toast.makeText(requireContext(), "GPS fix unavailable; tap map manually.", Toast.LENGTH_SHORT).show()
            }
        } catch (_: SecurityException) { }
    }

    private fun searchVillage() {
        val q = binding.etSearchVillage.text.toString().trim()
        lifecycleScope.launch {
            val res = RetrofitClient.api.searchLocations(q)
            val first = res.body()?.items?.firstOrNull()
            if (first != null) {
                updateSelectedPoint(first.latitude, first.longitude)
                binding.osmMap.controller.animateTo(GeoPoint(first.latitude, first.longitude))
                binding.etVillageInput.setText(first.villageName)
            } else {
                Toast.makeText(requireContext(), "Village not found in index.", Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun saveAndAssess() {
        val propName = binding.etPropertyName.text.toString().trim().ifEmpty { "My Home/Farm Plot" }
        val village = binding.etVillageInput.text.toString().trim().ifEmpty { "Bhoom" }
        val gut = binding.etGutNumber.text.toString().trim().ifEmpty { null }

        lifecycleScope.launch {
            try {
                val pRes = RetrofitClient.api.createProperty(
                    session.getBearer(),
                    PropertyCreateBody(
                        propertyName = propName,
                        villageName = village,
                        gutSurveyNumber = gut,
                        latitude = selectedLat,
                        longitude = selectedLon
                    )
                )
                val prop = pRes.body() ?: return@launch
                session.saveLastPropertyId(prop.id)

                val aRes = RetrofitClient.api.runAssessment(
                    session.getBearer(),
                    AssessmentCreateBody(propertyId = prop.id, packageTier = "free")
                )
                val body = aRes.body() ?: return@launch
                latestReportId = body.reportId
                latestReportNo = body.reportNumber

                // Plot candidate VES points on map
                body.result.candidatePoints.forEach { cp ->
                    val m = Marker(binding.osmMap).apply {
                        position = GeoPoint(cp.latitude, cp.longitude)
                        title = "${cp.label}: ${cp.note}"
                    }
                    binding.osmMap.overlays.add(m)
                }
                binding.osmMap.invalidate()

                binding.cardResult.visibility = View.VISIBLE
                binding.tvResultSummary.text = buildString {
                    appendLine("Report: ${body.reportNumber}")
                    appendLine("Classification: ${body.result.potentialClass}")
                    appendLine("Confidence: ${body.result.confidenceLevel}")
                    appendLine("Missing Official Layers: ${body.result.missingDatasets.size}")
                    appendLine("\nNext Step: ${body.result.recommendations.firstOrNull().orEmpty()}")
                }
            } catch (e: Exception) {
                Toast.makeText(requireContext(), "Error: ${e.localizedMessage}", Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun downloadPdf() {
        val rid = latestReportId ?: return
        lifecycleScope.launch {
            val res = RetrofitClient.api.downloadReport(session.getBearer(), rid)
            val body = res.body() ?: return@launch
            val dir = File(requireContext().cacheDir, "reports").apply { mkdirs() }
            val file = File(dir, "${latestReportNo ?: rid}.pdf")
            file.writeBytes(body.bytes())
            val uri = FileProvider.getUriForFile(requireContext(), "${requireContext().packageName}.fileprovider", file)
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/pdf")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(Intent.createChooser(intent, "Open Groundwater Assessment PDF"))
        }
    }

    override fun onResume() { super.onResume(); binding.osmMap.onResume() }
    override fun onPause() { super.onPause(); binding.osmMap.onPause() }
    override fun onDestroyView() { super.onDestroyView(); _binding = null }
}
