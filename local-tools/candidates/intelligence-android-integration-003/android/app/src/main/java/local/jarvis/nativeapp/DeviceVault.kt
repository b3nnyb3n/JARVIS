package local.jarvis.nativeapp

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import org.json.JSONObject

/** Only device credential/endpoint metadata. No transcript, draft or session token.
 * Backup is disabled in the manifest. Lost keys fail closed and require re-pairing.
 */
class DeviceVault(context: Context, private val profile: ClientProfile = ClientProfile.LEGACY, private val binding: DailyBinding? = null) {
    private val prefs = context.getSharedPreferences(profile.vaultName, Context.MODE_PRIVATE)
    private val alias = profile.vaultName
    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        }.generateKey()
    }
    fun save(base: String, device: String, credential: String) {
        privateEndpoint(base)
        require(device.matches(Regex("[a-f0-9]{32}")) && credential.matches(Regex("[A-Za-z0-9_-]{43}")))
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key()) }
        val payload = obj("endpoint" to base, "device" to device, "credential" to credential)
        if (profile == ClientProfile.DAILY) {
            val scope = requireNotNull(binding)
            require(base == scope.endpoint && device == scope.device)
            require(!prefs.contains("value")) { "Daily enrolment is already present" }
            payload.put("conversation_id",scope.group).put("authority",scope.authority).put("principal",scope.principal).put("project",scope.project)
            if (scope.modelSlot != null) payload.put("model_slot",scope.modelSlot).put("model_label",scope.modelLabel)
        }
        val raw = payload.toString().toByteArray(Charsets.UTF_8)
        val encrypted = cipher.doFinal(raw)
        check(prefs.edit().putString("iv", Base64.encodeToString(cipher.iv, Base64.NO_WRAP))
            .putString("value", Base64.encodeToString(encrypted, Base64.NO_WRAP)).commit())
    }
    private fun readRecord(): JSONObject? {
        val raw = prefs.getString("value", null) ?: return null
        val iv = Base64.decode(requireNotNull(prefs.getString("iv", null)), Base64.NO_WRAP)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv)) }
        return JSONObject(cipher.doFinal(Base64.decode(raw, Base64.NO_WRAP)).toString(Charsets.UTF_8))
    }
    companion object {
        internal fun savedDailyBinding(context: Context): DailyBinding? {
            val d = DeviceVault(context,ClientProfile.DAILY).readRecord() ?: return null
            return DailyBinding(d.getString("endpoint"),d.getString("authority"),d.getString("principal"),
                d.getString("device"),d.getString("project"),d.getString("conversation_id"),
                if (d.isNull("model_slot")) null else d.getString("model_slot"),
                if (d.isNull("model_label")) null else d.getString("model_label"))
        }
    }
    fun load(): JSONObject? {
        return readRecord()?.also { data ->
            if (profile == ClientProfile.DAILY) {
                val scope = requireNotNull(binding)
                require(data.getString("authority") == scope.authority && data.getString("principal") == scope.principal &&
                    data.getString("project") == scope.project && data.getString("endpoint") == scope.endpoint &&
                    data.getString("device") == scope.device && data.getString("conversation_id") == scope.group &&
                    (if (data.isNull("model_slot")) null else data.getString("model_slot")) == scope.modelSlot &&
                    (if (data.isNull("model_label")) null else data.getString("model_label")) == scope.modelLabel)
            }
        }
    }
}
