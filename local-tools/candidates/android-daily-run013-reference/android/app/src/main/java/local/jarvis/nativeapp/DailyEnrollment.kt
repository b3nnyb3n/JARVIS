package local.jarvis.nativeapp

/** The owner copies the eight nonsecret fields displayed by the PC's approved setup window.
 * The invitation is a separate process-memory value. Neither gives provider authority.
 */
internal object DailySetupProfile {
    val fields = setOf("endpoint","authority","principal","device","project","group","model_slot","model_label")
    fun parse(values: Map<String,String>): DailyBinding {
        require(values.keys == fields && values.values.all { it.isNotBlank() && it.length <= 253 })
        require(values.getValue("principal").length <= 100)
        require(values.getValue("model_slot") == "public-qwen4" &&
            values.getValue("model_label") == "Windows local Qwen 4B")
        return DailyBinding(values.getValue("endpoint"),values.getValue("authority"),
            values.getValue("principal"),values.getValue("device"),values.getValue("project"),
            values.getValue("group"),values.getValue("model_slot"),values.getValue("model_label"))
    }
}

/** Android implements claim as a committed, nonsecret durable marker. No reset is exposed.
 * Any failure after claim is uncertain and requires Windows inspection, not another invitation.
 */
internal interface DailySetupStorage {
    fun canClaim(): Boolean
    fun claim(binding: DailyBinding): Boolean
    fun save(binding: DailyBinding, credential: String)
}
internal class DailyEnrollmentAttempt private constructor(val binding: DailyBinding,
    private val storage: DailySetupStorage) {
    private var consumed = false
    @Synchronized fun accept(device: String, principal: String, projects: List<String>,
                             session: String, token: String, credential: String) {
        check(!consumed)
        consumed = true
        require(device == binding.device && principal == binding.principal && projects == listOf(binding.project))
        require(session.matches(Regex("[a-f0-9]{32}")) && secretFormat(token) && secretFormat(credential))
        storage.save(binding,credential)
        // The pair token is intentionally not admitted. The owner must close setup and open a
        // distinct connection window, then renew against authority_id + exact group/route.
    }
    companion object {
        fun secretFormat(s: String) = s.matches(Regex("[A-Za-z0-9_-]{43}"))
        fun begin(binding: DailyBinding, invitation: String, storage: DailySetupStorage): DailyEnrollmentAttempt {
            require(secretFormat(invitation) && binding.modelSlot == "public-qwen4" &&
                binding.modelLabel == "Windows local Qwen 4B")
            check(storage.canClaim() && storage.claim(binding)) { "Daily enrollment is held for owner inspection." }
            return DailyEnrollmentAttempt(binding,storage)
        }
    }
}
