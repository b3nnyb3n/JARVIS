package local.jarvis.nativeapp

import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue

enum class ClientProfile(val vaultName: String, val journalName: String) {
    LEGACY("jarvis_device_v1", "native_delivery_v1"),
    DAILY("jarvis_daily_device_v1", "native_daily_delivery_v1")
}

/** Trusted enrolment/window configuration. Never learn authority or route from an editable setting. */
data class DailyBinding(
    val endpoint: String,
    val authority: String,
    val principal: String,
    val device: String,
    val project: String,
    val group: String,
    val modelSlot: String? = null,
    val modelLabel: String? = null
) {
    init {
        require(Regex("[a-f0-9]{64}").matches(authority) && principal.isNotBlank())
        require(listOf(device, project, group).all(::turnId))
        require(privateEndpoint(endpoint).toString() == endpoint)
        require((modelSlot == null) == (modelLabel == null))
        if (modelSlot != null) {
            require(Regex("[a-z0-9][a-z0-9_-]{0,63}").matches(modelSlot))
            require(!modelLabel.isNullOrBlank())
        }
    }
    internal fun permits(base: String, who: String, dev: String, proj: String, thread: String?) =
        endpoint == base && principal == who && device == dev && project == proj && group == thread
}

private fun turnId(value: String?) = value != null && Regex("[a-f0-9]{32}").matches(value)
internal data class TurnAnchor(val binding: DailyBinding, val command: String) {
    init { require(turnId(command)) }
}
internal data class TurnView(val command: String, val preparation: String?, val request: String?,
    val commandState: String, val modelState: String?, val model: String?, val text: String?, val answer: String?)

/** Ephemeral read identity. No method here can write a journal or dispatch a provider request. */
internal data class ExactTurnRead(val anchor: TurnAnchor, val ticket: ClientCoordinator.Ticket,
                                 private val owner: ClientCoordinator) {
    init { require(!ticket.mutation && ticket.project == anchor.binding.project && ticket.id != anchor.command) }
    fun packet(): Map<String, Any?> = linkedMapOf("schema" to "jarvis.mobile-command/2",
        "id" to ticket.id, "project" to ticket.project, "operation" to "conversation.turn",
        "expected_revision" to null, "arguments" to mapOf("conversation_id" to anchor.binding.group,
            "command_id" to anchor.command))
    fun accept(c: ClientCoordinator, active: TurnAnchor?, outerId: String, outerProject: String,
               data: Map<String,String?>): TurnView {
        require(c === owner && c.current(ticket) && active == anchor && outerId == ticket.id && outerProject == ticket.project)
        require(data.keys == fields && data["command_id"] == anchor.command && data["conversation_id"] == anchor.binding.group)
        val state = data["command_state"]
        require(state in setOf("admitted","returned","unresolved"))
        val prep = data["preparation_id"]; val request = data["request_id"]
        val model = data["model"]; val status = data["model_state"]; val text = data["text"]; val answer = data["answer"]
        if (state == "returned") {
            require(turnId(prep) && !model.isNullOrBlank() && !status.isNullOrBlank() && !text.isNullOrBlank())
            require(request == null || turnId(request))
            if (status == "complete") require(turnId(request) && !answer.isNullOrBlank())
            else require(answer == null)
        } else require(listOf(prep,request,model,status,text,answer).all { it == null })
        return TurnView(anchor.command,prep,request,requireNotNull(state),status,model,text,answer)
    }
    companion object {
        val fields = setOf("command_id","conversation_id","command_state","preparation_id","request_id",
            "model","model_state","text","answer")
    }
}

internal data class OpenedDailyGroup(
    val project: String,
    val group: String,
    val exactRead: Boolean,
    val modelSlot: String?,
    val modelLabel: String?
) {
    val canPrepare: Boolean get() = modelSlot != null && !modelLabel.isNullOrBlank()
    fun page(ticket: ClientCoordinator.Ticket, cursor: Int, limit: Int): Map<String,Any?> {
        require(!ticket.mutation && ticket.project == project && cursor >= 0 && limit in 1..50)
        return linkedMapOf("schema" to "jarvis.mobile-command/2","id" to ticket.id,
            "project" to project,"operation" to "conversation.page","expected_revision" to null,
            "arguments" to mapOf("conversation_id" to group,"cursor" to cursor,"limit" to limit))
    }
}

internal fun DailyBinding.sessionRequest(base: String, enrolledDevice: String, credential: String): Map<String,String> {
    require(endpoint == base && device == enrolledDevice && Regex("[A-Za-z0-9_-]{43}").matches(credential))
    return mapOf("device" to enrolledDevice,"credential" to credential)
}

internal fun DailyBinding.opened(
    authorityId: String,
    who: String,
    enrolledDevice: String,
    projects: List<String>,
    sharedProject: String,
    sharedGroup: String,
    reads: List<String>,
    sharedModelSlot: String? = null,
    sharedModelLabel: String? = null
): OpenedDailyGroup {
    require(authority == authorityId && projects == listOf(project) &&
        permits(endpoint,who,enrolledDevice,sharedProject,sharedGroup))
    require(modelSlot == sharedModelSlot && modelLabel == sharedModelLabel)
    require((sharedModelSlot == null) == (sharedModelLabel == null))
    return OpenedDailyGroup(project,group,"conversation.turn" in reads,modelSlot,modelLabel)
}

internal enum class DailyAvailability(val label: String, val canRenew: Boolean) {
    ABSENT("Daily profile requires a separately provisioned owner binding. No connection attempted.", false),
    CHECKING("Checking this profile's saved enrolment.", false),
    UNAVAILABLE("Daily enrolment unavailable for the configured endpoint. No connection attempted.", false),
    READY("Daily enrolment available for this endpoint.", true)
}
internal fun dailyAvailability(binding: DailyBinding?, checking: Boolean, credentialEndpoint: String?, base: String) = when {
    binding == null -> DailyAvailability.ABSENT
    checking -> DailyAvailability.CHECKING
    credentialEndpoint != binding.endpoint || base != binding.endpoint -> DailyAvailability.UNAVAILABLE
    else -> DailyAvailability.READY
}

internal class DailyDraft {
    private var scope: DailyBinding? = null
    private var draft by androidx.compose.runtime.mutableStateOf("")
    fun read(selected: DailyBinding?) = if (selected != null && selected == scope) draft else ""
    fun write(selected: DailyBinding?, value: String) {
        scope = selected
        draft = if (selected == null) "" else value
    }
}

internal fun dailyModelLabel(state: String?) = when (state) {
    null -> "Awaiting a linked PC request"
    "prepared_not_authorized" -> "Prepared for PC review"
    "pending" -> "Awaiting PC dispatch"
    "running" -> "Running on PC"
    "cancel_requested" -> "Stop requested on PC"
    "complete" -> "Complete"
    "cancelled" -> "Cancelled"
    "unknown" -> "Unknown"
    else -> state
}

/** The receipt read owns delivery settlement. The exact-turn read owns answer projection. */
internal class DailyPrepareReceipt(val anchor: TurnAnchor, private val ticket: ClientCoordinator.Ticket,
                                   private val owner: ClientCoordinator) {
    init { require(!ticket.mutation && ticket.project == anchor.binding.project && owner.pending()?.id == anchor.command) }
    fun packet(): Map<String,Any?> = mapOf("schema" to "jarvis.mobile-command/2","id" to ticket.id,
        "project" to ticket.project,"operation" to "outcome","expected_revision" to null,
        "arguments" to mapOf("command_id" to anchor.command))
    fun reconcile(c: ClientCoordinator, presentation: DeliveryPresentation, active: TurnAnchor?, outer: String,
        project: String, original: String, operation: String, state: String): Boolean {
        if (c !== owner || !c.current(ticket) || active != anchor || outer != ticket.id || project != ticket.project ||
            original != anchor.command || operation != "conversation.prepare" || state != "returned") return false
        return presentation.transition { c.resolve(ticket,outer,project,original,state) }
    }
}
