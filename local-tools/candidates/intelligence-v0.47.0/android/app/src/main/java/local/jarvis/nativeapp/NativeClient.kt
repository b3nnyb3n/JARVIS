package local.jarvis.nativeapp

import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.ArrayBlockingQueue

/** Boundary accepts immutable UTF-8 JSON. Future implementations must bind the
 * verified identity/session outside the request; JSON fields cannot grant scope.
 * Completion may arrive on any thread. No implementation opens a connection here.
 */
interface NativeTransport {
    val available: Boolean
    fun submit(command: ByteArray, completion: (Result<ByteArray>) -> Unit)
    fun close()
}
class HeldTransport : NativeTransport {
    override val available = false
    override fun submit(command: ByteArray, completion: (Result<ByteArray>) -> Unit) {
        completion(Result.failure(IllegalStateException("Native transport remains held")))
    }
    override fun close() = Unit
}

internal fun obj(vararg pairs: Pair<String, Any?>) = JSONObject().apply {
    pairs.forEach { (key, value) -> put(key, value ?: JSONObject.NULL) }
}
internal fun JSONObject.rows(key: String): List<JSONObject> {
    val array = optJSONArray(key) ?: return emptyList()
    return (0 until array.length()).map { array.getJSONObject(it) }
}
private fun digest(bytes: ByteArray) = MessageDigest.getInstance("SHA-256")
    .digest(bytes).joinToString("") { "%02x".format(it.toInt() and 255) }

/** This is a delivery pointer only, never an Android memory/task database.
 * No payload, token, note, response, credential or approval is saved here.
 */
private class DeliveryJournal(context: Context) : ClientCoordinator.Journal {
    private val prefs = context.getSharedPreferences("native_delivery_v1", Context.MODE_PRIVATE)
    override fun load(): ClientCoordinator.Pending? {
        val raw = prefs.getString("pending", null) ?: return null
        val j = JSONObject(raw)
        require(j.getInt("version") == 1)
        return ClientCoordinator.Pending(j.getString("id"), j.getString("project"),
            j.getString("principal"), j.getString("device"), j.getString("session"),
            j.getString("revision"), j.getString("digest"))
    }
    override fun save(value: ClientCoordinator.Pending?) {
        val editor = prefs.edit()
        if (value == null) editor.remove("pending") else editor.putString("pending", obj(
            "version" to 1, "id" to value.id, "project" to value.project,
            "principal" to value.principal, "device" to value.device, "session" to value.session,
            "revision" to value.revision, "digest" to value.digest).toString())
        check(editor.commit()) { "Cannot retain delivery identity; dispatch refused" }
    }
}

class NativeClient(context: Context, private val transport: NativeTransport = SecureTransport()) {
    private val vault = DeviceVault(context)
    @Volatile private var authEpoch = 0L
    private val main = Handler(Looper.getMainLooper())
    private val decoder = ThreadPoolExecutor(1, 1, 0, TimeUnit.MILLISECONDS, ArrayBlockingQueue<Runnable>(2))
    private var closed = false
    var taskRows by mutableStateOf(emptyList<JSONObject>()); private set
    var historyRows by mutableStateOf(emptyList<JSONObject>()); private set
    var preparationRows by mutableStateOf(emptyList<JSONObject>()); private set
    var conversationRows by mutableStateOf(emptyList<JSONObject>()); private set
    var conversationId by mutableStateOf<String?>(null); private set
    var pageCursor by mutableStateOf(0); private set
    var pageMore by mutableStateOf(false); private set
    var authorizedProjects by mutableStateOf(emptyList<String>()); private set
    var lastOperation by mutableStateOf(""); private set
    internal val displayedOperation: String get() = workspaceDisplayedOperation(walkthrough,lastOperation,
        fixture.getOrNull(position)?.optJSONObject("command")?.optString("operation"))
    private fun publishSnapshot(data: JSONObject) {
        snapshot = data; taskRows = data.rows("tasks"); historyRows = data.rows("history"); preparationRows = data.rows("preparations")
    }
    fun clearDetail() { detail = JSONObject() }
    fun loadWalkthrough(read: () -> ByteArray, done: (String) -> Unit) {
        if (busy || closed || transport.available) return
        busy = true
        decoder.execute {
            val parsed = runCatching { parseWalkthrough(read()) }
            main.post {
                if (!closed) {
                    busy = false
                    parsed.fold({ fixture = it; done("Recorded synthetic evidence; no live operations.") },
                        { done("Recorded evidence could not be read. Existing delivery identity was preserved.") })
                }
            }
        }
    }
    private val coordinator = ClientCoordinator(DeliveryJournal(context))
    private val deliveryPresentation = DeliveryPresentation(coordinator)
    internal val deliveryAttention: DeliveryAttention get() = deliveryPresentation.attention
    var snapshot by mutableStateOf(JSONObject()); private set
    var detail by mutableStateOf(JSONObject()); private set
    var notice by mutableStateOf("HELD · No phone connection or provider execution is configured."); private set
    var busy by mutableStateOf(false); private set
    var walkthrough by mutableStateOf(false); private set
    var position by mutableStateOf(-1); private set
    var session: String? = null; private set
    private var project = ""
    private var identity: Triple<String, String, String>? = null
    private var fixture = emptyList<JSONObject>()
    val ready: Boolean get() = !walkthrough && !busy && transport.available && coordinator.ready()
    val pendingDelivery: String get() = deliveryAttention.id ?: "None"
    val canClosePending: Boolean get() = !walkthrough && !busy && transport.available && coordinator.canReconcile()
    var deliveryResolution by mutableStateOf(""); private set
    fun closePending() {
        if (!canClosePending) return
        val p = coordinator.pending() ?: return
        // Retain the original pointer throughout this separate, explicit closure.
        send("delivery.close", obj("pending" to obj("id" to p.id, "project" to p.project,
            "principal" to p.principal, "device" to p.device, "session" to p.session,
            "revision" to p.revision, "digest" to p.digest)), false)
    }
    val count: Int get() = fixture.size

    private var savedCredentialEndpoint by mutableStateOf<String?>(null)
    private var checkingCredential by mutableStateOf(true)
    private fun endpointIn(saved: JSONObject): String = checkedCredentialEndpoint(
        saved.getString("endpoint"), saved.getString("device"), saved.getString("credential"))

    init {
        // Only canonical endpoint availability reaches UI state; decrypt off the UI thread.
        decoder.execute {
            val endpoint = runCatching { vault.load()?.let { endpointIn(it) } }.getOrNull()
            main.post {
                if (!closed && authEpoch == 0L) savedCredentialEndpoint = endpoint
                checkingCredential = false
            }
        }
    }
    fun canReconnect(base: String): Boolean = !checkingCredential && canReconnectTo(base, savedCredentialEndpoint)
    fun reconnectHint(base: String): String = when {
        checkingCredential -> "Checking this device's saved credential."
        savedCredentialEndpoint == null -> "No readable saved credential. Complete Pair once with this PC first."
        !canReconnect(base) -> "Saved credential belongs to a different endpoint. Enter its exact private HTTPS address."
        else -> "Saved credential is available for this endpoint. Reconnecting still requires an active authorised PC window."
    }

    fun connect(base: String, invitation: String?) {
        if (busy || closed || walkthrough) return
        val secure = transport as? SecureTransport ?: return
        if (invitation == null && !canReconnect(base)) {
            notice = connectionNotice(ConnectionProblem(ConnectionStage.CREDENTIAL_READ)); return
        }
        busy = true; val epoch = ++authEpoch
        notice = "Connecting once to the selected private endpoint. No provider request is included."
        decoder.execute {
            try {
                val endpoint = atConnectionStage(ConnectionStage.ENDPOINT) { privateEndpoint(base).toString() }
                val saved = if (invitation == null) atConnectionStage(ConnectionStage.CREDENTIAL_READ) {
                    requireNotNull(vault.load()).also { require(endpointIn(it) == endpoint) }
                } else null
                if (saved == null) atConnectionStage(ConnectionStage.INVITATION) {
                    require(invitation != null && invitation.matches(Regex("[A-Za-z0-9_-]{43}")))
                }
                val body = if (saved != null) obj("device" to saved.getString("device"), "credential" to saved.getString("credential")) else obj("invitation" to invitation)
                secure.authenticate(endpoint, if (saved != null) "v1/session" else "v1/pair", body.toString().toByteArray(Charsets.UTF_8)) { returned ->
                    val parsed = runCatching {
                        val bytes = returned.getOrThrow()
                        val result = atConnectionStage(ConnectionStage.RESPONSE) {
                            val data = JSONObject(bytes.toString(Charsets.UTF_8))
                            val device = saved?.getString("device") ?: data.getString("device")
                            require(device.matches(Regex("[a-f0-9]{32}")) && data.getString("session").matches(Regex("[a-f0-9]{32}")))
                            require(data.getString("token").matches(Regex("[A-Za-z0-9_-]{43}")) && data.getString("principal").length in 1..100)
                            val projects = data.getJSONArray("projects")
                            require(projects.length() in 1..8)
                            for (i in 0 until projects.length()) require(projects.getString(i).matches(Regex("[a-f0-9]{32}")))
                            if (saved == null) require(data.getString("credential").matches(Regex("[A-Za-z0-9_-]{43}")))
                            Triple(data, device, (0 until projects.length()).map { projects.getString(it) })
                        }
                        if (saved == null) atConnectionStage(ConnectionStage.CREDENTIAL_WRITE) {
                            vault.save(endpoint, result.second, result.first.getString("credential"))
                        }
                        result
                    }
                    main.post {
                        if (!closed && authEpoch == epoch) {
                            busy = false; checkingCredential = false
                            parsed.fold({ (data, device, projects) ->
                                savedCredentialEndpoint = endpoint
                                secure.admit(endpoint, data.getString("token"))
                                identity = Triple(data.getString("principal"), device, data.getString("session"))
                                authorizedProjects = projects
                                if (projects.size == 1) connected(data.getString("principal"), device, data.getString("session"), projects.single())
                                else notice = "Authenticated. Select the explicitly permitted project below."
                            }, {
                                if ((it as? ConnectionProblem)?.stage == ConnectionStage.CREDENTIAL_WRITE) savedCredentialEndpoint = null
                                notice = connectionNotice(it)
                            })
                        }
                    }
                }
            } catch (error: Exception) {
                main.post {
                    if (!closed && authEpoch == epoch) {
                        busy = false; checkingCredential = false
                        if ((error as? ConnectionProblem)?.stage == ConnectionStage.CREDENTIAL_READ) savedCredentialEndpoint = null
                        notice = connectionNotice(error)
                    }
                }
            }
        }
    }

    /** Called only by a future qualified transport after identity verification.
     * No UI control synthesises an identity or bypasses held transport.
     */
    fun connected(principal: String, device: String, sessionIdentity: String, projectId: String) {
        check(Looper.myLooper() == Looper.getMainLooper())
        check(transport.available && !walkthrough)
        deliveryPresentation.transition { coordinator.connect(principal, device, sessionIdentity, projectId) }
        identity = Triple(principal, device, sessionIdentity)
        project = projectId; publishSnapshot(JSONObject()); detail = JSONObject(); refresh()
    }

    private fun parseWalkthrough(bytes: ByteArray): List<JSONObject> {
        require(bytes.size <= 1_000_000)
        val data = JSONObject(bytes.toString(Charsets.UTF_8))
        require(data.getString("schema") == "jarvis.native-fixture/1" &&
            data.getString("scope") == "recorded_synthetic_only")
        return data.rows("steps").also { require(it.size == 14) }
    }
    fun installWalkthrough(bytes: ByteArray) { fixture = parseWalkthrough(bytes) }
    fun showRecorded(index: Int) {
        check(!busy && !transport.available)
        require(index in fixture.indices)
        walkthrough = true; position = index
        val step = fixture[index]
        publishSnapshot(step.getJSONObject("snapshot"))
        detail = step.getJSONObject("response").getJSONObject("result").getJSONObject("data")
        notice = "Recorded synthetic walkthrough Â· ${step.getString("label")} Â· no action dispatched"
    }
    fun leaveWalkthrough() {
        walkthrough = false; position = -1; publishSnapshot(JSONObject()); detail = JSONObject()
        notice = "HELD Â· No transport configured. Delivery pointer: $pendingDelivery"
    }
    fun refresh() = send("snapshot", obj("session" to session), false)
    fun inspectDelivery() {
        val id = coordinator.pending()?.id ?: return
        send("outcome", obj("command_id" to id), false)
    }
    fun selectSession(id: String) { session = id; refresh() }
    fun selectProject(id: String) {
        if (busy || walkthrough || !transport.available) return
        val who = identity ?: return
        require(id in authorizedProjects)
        session = null; conversationId = null; conversationRows = emptyList(); connected(who.first, who.second, who.third, id)
    }
    fun selectConversation(id: String) {
        if (!ready) return
        conversationId = id; session = id; conversationRows = emptyList(); pageCursor = 0; pageMore = false
        clearDetail(); readConversation(false)
    }
    fun readConversation(next: Boolean) {
        val id = conversationId ?: return
        send("conversation.page", obj("conversation_id" to id, "cursor" to if (next) pageCursor else 0, "limit" to 20), false)
    }
    fun command(operation: String, arguments: JSONObject) = send(operation, arguments, true)
    fun inspectPreparation(id: String) = send("request.inspect", obj("preparation_id" to id), false)

    private fun send(operation: String, arguments: JSONObject, mutation: Boolean) {
        if (walkthrough || busy || !transport.available) {
            notice = "HELD Â· No action sent. Use the labelled recorded walkthrough."; return
        }
        var ticket: ClientCoordinator.Ticket? = null
        try {
            val intent = obj("operation" to operation, "arguments" to arguments)
            // Reject oversized input before recording possible dispatch.
            val command = obj("schema" to "jarvis.mobile-command/2", "id" to "0".repeat(32),
                "project" to project, "operation" to operation,
                "expected_revision" to coordinator.revision(), "arguments" to arguments)
            require(command.toString().toByteArray(Charsets.UTF_8).size <= 32768)
            ticket = if (mutation) deliveryPresentation.transition { coordinator.begin(digest(intent.toString().toByteArray(Charsets.UTF_8))) } else coordinator.read()
            command.put("id", ticket.id)
            val bytes = command.toString().toByteArray(Charsets.UTF_8)
            busy = true; notice = "Waiting for an authoritative receipt. Task completion is a separate decision."
            val issued = requireNotNull(ticket)
            transport.submit(bytes) { result ->
                try {
                    decoder.execute {
                        val decoded = runCatching {
                            val returned = result.getOrThrow(); require(returned.size <= 131072)
                            JSONObject(returned.toString(Charsets.UTF_8))
                        }
                        main.post { complete(issued, operation, digest(bytes), decoded) }
                    }
                } catch (error: Exception) { main.post { complete(issued, operation, digest(bytes), Result.failure(error)) } }
            }
        } catch (error: Exception) {
            ticket?.let { deliveryPresentation.transition { coordinator.uncertain(it) } }
            busy = false
            notice = if (ticket == null) "Not sent. Delivery identity could not be prepared; existing pending work is preserved."
                else commandFailureNotice(error, coordinator.pending() != null)
        }
    }
    private fun resolveDelivery(ticket: ClientCoordinator.Ticket, id: String, projectId: String, data: JSONObject, directClosed: Boolean = false): Boolean {
        if (directClosed) require(data.getString("state") == "closed_without_admission" && id == data.getString("command_id"))
        if (data.getString("state") != "closed_without_admission")
            return deliveryPresentation.transition { coordinator.resolve(ticket, id, projectId, data.getString("command_id"), data.getString("state")) }
        val closure = data.getJSONObject("closure"); val original = closure.getJSONObject("pending")
        val actor = closure.getJSONObject("closed_by")
        require(closure.getString("schema") == "jarvis.mobile-command-closure/1")
        require(closure.getString("binding").matches(Regex("[a-f0-9]{64}")))
        require(closure.getString("id") == data.getString("command_id") && closure.getString("id") == original.getString("id"))
        require(closure.getString("project_id") == projectId && original.getString("project") == projectId)
        require(actor.getString("principal") == original.getString("principal") && actor.getString("device") == original.getString("device"))
        val pending = ClientCoordinator.Pending(
            original.getString("id"), original.getString("project"), original.getString("principal"),
            original.getString("device"), original.getString("session"), original.getString("revision"), original.getString("digest"))
        return if (directClosed) deliveryPresentation.transition { coordinator.closedReply(ticket, id, projectId, data.getString("command_id"), data.getString("state"), pending) }
            else deliveryPresentation.transition { coordinator.resolveClosure(ticket, id, projectId, pending) }
    }
    private fun validatePolicy(data: JSONObject, operation: String) {
        require(data.getString("state") == if (operation == "policy.propose") "proposed" else "reviewed")
        require(data.getString("binding").matches(Regex("[a-f0-9]{64}")))
        val rules = data.getJSONObject("rules")
        require(rules.length() == 9 && rules.getString("scope") == "public_synthetic"
            && rules.getString("retention") == "preserve_history_and_evidence"
            && rules.getString("drafts") == "process_only" && rules.getString("copies") == "existing_receipts_only")
        listOf("execution_authority", "task_context", "reviewed_notes", "search_excerpts", "conversation_history").forEach { require(rules.get(it) is Boolean) }
        require(!rules.getBoolean("execution_authority"))
    }
    private fun complete(ticket: ClientCoordinator.Ticket, operation: String, sentDigest: String, result: Result<JSONObject>) {
        if (closed || !coordinator.current(ticket)) return
        var refreshAfterResolution = false
        try {
            val response = result.getOrThrow()
            require(response.getString("schema") == "jarvis.mobile-response/1")
            if (response.getString("status") == "denied") {
                deliveryPresentation.transition { coordinator.uncertain(ticket) }
                notice = commandDenialNotice(coordinator.pending() != null)
                return
            }
            val id = response.getString("id"); val projectId = response.getString("project")
            if (response.getString("status") == "closed") {
                require(resolveDelivery(ticket, id, projectId, response.getJSONObject("result"), directClosed = true))
                deliveryResolution = "Original command closed without admission. No action was replayed."
                refreshAfterResolution = true
                return
            }
            if (response.getString("status") == "refused") {
                if (operation == "delivery.close") {
                    deliveryPresentation.transition { coordinator.uncertain(ticket) }
                    notice = "Closure not confirmed. Original pending delivery is preserved; inspect Activity."
                    return
                }
                val refusal = response.getJSONObject("result"); val actor = refusal.getJSONObject("actor")
                require(deliveryPresentation.transition { coordinator.refused(ticket, id, projectId, refusal.getString("command_sha256"), sentDigest,
                    actor.getString("principal"), actor.getString("device"), actor.getString("session"), refusal.getString("admission")) })
                detail = JSONObject(); notice = "Not admitted: no operation started. Refresh state, review the change, then choose your next action. Nothing was retried."
                return
            }
            if (response.getString("status") != "ok") {
                deliveryPresentation.transition { coordinator.uncertain(ticket) }; notice = "Delivery needs review. Read snapshot and exact command outcome; no automatic retry."
                return
            }
            val envelope = response.getJSONObject("result"); val data = envelope.getJSONObject("data")
            val revision = envelope.getString("revision")
            // Validate fields used by presentation BEFORE consuming the durable pointer.
            if (operation in listOf("policy.propose", "policy.review")) validatePolicy(data, operation)
            if (operation in listOf("session.create", "context.stage")) data.getString("session")
            if (operation == "conversation.create") data.getString("id")
            if (operation == "conversation.page") {
                require(data.getString("conversation_id") == conversationId)
                data.rows("turns"); data.getInt("cursor"); data.getBoolean("more")
            }
            val resolution = operation in listOf("outcome", "delivery.close")
            val accepted = if (resolution) resolveDelivery(ticket, id, projectId, data)
                else if (ticket.mutation) deliveryPresentation.transition { coordinator.returned(ticket, id, projectId, revision) }
                else deliveryPresentation.transition { coordinator.snapshot(ticket, id, projectId, revision) }
            if (!accepted) {
                // A response arrived but failed correlation/resolution: it is no longer merely waiting.
                deliveryPresentation.transition { coordinator.uncertain(ticket) }
                notice = "Pending delivery remains unresolved or the response did not match. Nothing was replayed."; return
            }
            detail = data; lastOperation = operation
            if (operation == "snapshot") publishSnapshot(data)
            if (operation in listOf("policy.propose", "policy.review")) {
                // Use the confirmed, projected policy response; no extra HTTP call or replay.
                publishSnapshot(JSONObject(snapshot.toString()).put("policy", data))
            }
            if (operation == "session.create" || operation == "context.stage") session = data.getString("session")
            if (operation == "conversation.create") { conversationId = data.getString("id"); session = conversationId; conversationRows = emptyList(); pageCursor = 0; pageMore = false }
            if (operation == "conversation.page") {
                conversationRows = data.rows("turns"); pageCursor = data.getInt("cursor"); pageMore = data.getBoolean("more")
            }
            if (resolution) {
                deliveryResolution = if (data.getString("state") == "closed_without_admission")
                    "Original command closed without admission. No action was replayed."
                    else "Original command receipt inspected. Provider outcome and task status remain separate."
                refreshAfterResolution = true
            }
            notice = if (coordinator.pending() != null) "Connected; a prior command is still unresolved. Inspect Activity before further changes."
                else if (operation == "policy.propose") "Proposal saved. Review the displayed exact rules below."
                else if (operation == "policy.review") "Exact rules reviewed and saved. Continue in Assistant."
                else "Receipt retained. Provider outcome and task status remain separate."
        } catch (error: Exception) {
            deliveryPresentation.transition { coordinator.uncertain(ticket) }; notice = commandFailureNotice(error, coordinator.pending() != null)
        } finally {
            busy = false
            // One read after a VERIFIED resolution; never resubmit an operation.
            if (refreshAfterResolution && !closed && transport.available) refresh()
        }
    }
    fun close() { closed = true; disconnect(); decoder.shutdownNow() }
    fun disconnect() {
        authEpoch++
        deliveryPresentation.transition { coordinator.disconnect() }; identity = null; transport.close(); busy = false
        publishSnapshot(JSONObject()); detail = JSONObject()
        authorizedProjects = emptyList(); conversationId = null; conversationRows = emptyList(); pageCursor = 0; pageMore = false
        notice = "Disconnected. Pending delivery stays unknown; no automatic replay."
    }
}
