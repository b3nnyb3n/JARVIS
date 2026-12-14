package local.jarvis.nativeapp

import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONObject
import java.util.concurrent.Executors

/** Only daily-owned namespaces are examined. The legacy vault and journal are never opened here. */
private class AndroidDailySetupStorage(private val context: Context): DailySetupStorage {
    private val attempt = context.getSharedPreferences("jarvis_daily_setup_attempt_v1",Context.MODE_PRIVATE)
    private val dailyVault = context.getSharedPreferences(ClientProfile.DAILY.vaultName,Context.MODE_PRIVATE)
    private val dailyJournal = context.getSharedPreferences(ClientProfile.DAILY.journalName,Context.MODE_PRIVATE)
    override fun canClaim(): Boolean = synchronized(lock) {
        !attempt.contains("attempt") && !dailyVault.contains("value") && !dailyVault.contains("iv") &&
            !dailyJournal.contains("pending")
    }
    private fun marker(binding: DailyBinding): String = obj("authority" to binding.authority,
        "device" to binding.device,"project" to binding.project,"group" to binding.group,
        "endpoint" to binding.endpoint,"principal" to binding.principal,"model_slot" to binding.modelSlot,
        "model_label" to binding.modelLabel).toString()
    override fun claim(binding: DailyBinding): Boolean = synchronized(lock) {
        if (!canClaim()) false else attempt.edit().putString("attempt",marker(binding)).commit()
    }
    override fun save(binding: DailyBinding, credential: String) = synchronized(lock) {
        check(attempt.getString("attempt",null) == marker(binding))
        check(!dailyVault.contains("value") && !dailyVault.contains("iv") && !dailyJournal.contains("pending"))
        DeviceVault(context,ClientProfile.DAILY,binding).save(binding.endpoint,binding.device,credential)
    }
    companion object { private val lock = Any() }
}

/** An explicitly initiated, separate setup operation. The setup transport never admits a bearer
 * and never renews automatically. A lost response preserves the durable marker for inspection.
 */
internal class DailySetupController(context: Context) {
    private val storage = AndroidDailySetupStorage(context.applicationContext)
    private val transport = SecureTransport()
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val lifecycle = Any()
    @Volatile private var closed = false
    var profileText by mutableStateOf(""); private set
    var invitation by mutableStateOf(""); private set
    var reviewed by mutableStateOf<DailyBinding?>(null); private set
    var busy by mutableStateOf(false); private set
    var status by mutableStateOf("Daily setup requires a separately approved Windows setup window."); private set
    val available: Boolean get() = !closed && !busy && runCatching { storage.canClaim() }.getOrDefault(false)
    val canRedeem: Boolean get() = available && reviewed != null && DailyEnrollmentAttempt.secretFormat(invitation)
    fun changeProfile(value: String) {
        if (!available) return
        profileText = if (value.length <= 4096) value else ""; reviewed = null
        invitation = ""
        status = "Review the exact owner-supplied profile before entering the invitation."
    }
    fun changeInvitation(value: String) {
        if (available && reviewed != null) invitation = if (value.length <= 43) value else ""
    }
    fun review() {
        if (!available) return
        reviewed = runCatching {
            require(profileText.toByteArray(Charsets.UTF_8).size <= 4096)
            val json = JSONObject(profileText)
            DailySetupProfile.parse(json.keys().asSequence().associateWith { json.get(it) as String })
        }.getOrNull()
        invitation = ""
        status = if (reviewed != null) "Compare these eight fields with the approved PC setup. Enter its one-use invitation separately."
            else "Invalid owner profile; setup is held. No connection attempted."
    }
    fun clearDraft() {
        if (!busy) { profileText = ""; invitation = ""; reviewed = null }
    }
    fun redeem(saved: (DailyBinding) -> Unit) {
        if (!canRedeem) return
        val binding = requireNotNull(reviewed)
        val code = invitation
        busy = true; invitation = ""; profileText = ""; reviewed = null
        status = "Submitting the reviewed daily invitation once. No conversation or model call is included."
        fun finish(success: Boolean) {
            transport.close()
            main.post {
                if (!closed) {
                    busy = false
                    status = if (success) "Daily credential saved. Close the PC setup window; use the separately approved connection window to renew."
                        else "Daily setup not confirmed. Inspect the nominated Windows device and retained setup marker. No retry or replacement invitation."
                    if (success) saved(binding)
                }
            }
        }
        worker.execute {
            try {
                synchronized(lifecycle) {
                    check(!closed)
                    val enrolled = DailyEnrollmentAttempt.begin(binding,code,storage)
                    transport.authenticate(binding.endpoint,"v1/pair",obj("invitation" to code).toString().toByteArray(Charsets.UTF_8)) { result ->
                        // Commit exact verified credentials only while this setup owner still exists.
                        val success = runCatching {
                            synchronized(lifecycle) {
                                check(!closed)
                                val data = JSONObject(result.getOrThrow().toString(Charsets.UTF_8))
                                val projects = data.getJSONArray("projects")
                                enrolled.accept(data.getString("device"),data.getString("principal"),
                                    (0 until projects.length()).map { projects.getString(it) },
                                    data.getString("session"),data.getString("token"),data.getString("credential"))
                            }
                        }.isSuccess
                        finish(success)
                    }
                }
            } catch (_: Exception) { finish(false) }
        }
    }
    fun close() {
        synchronized(lifecycle) { closed = true; transport.close() }
        worker.shutdownNow()
    }
}
