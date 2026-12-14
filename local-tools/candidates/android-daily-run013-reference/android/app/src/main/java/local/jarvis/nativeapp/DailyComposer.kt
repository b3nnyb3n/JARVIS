package local.jarvis.nativeapp

/** The ordinary daily Assistant and the offline peer test use these same action builders.
 * No credentials, journal, transport, provider or authorization lives here.
 */
internal data class DailyHistoryRow(val request: String?, val model: String?, val state: String,
    val text: String?, val answer: String?)
internal data class DailyComposerCall(val operation: String, val arguments: Map<String, Any?>)
internal class DailyComposer private constructor(private val group: String, private val slot: String,
    private val history: List<String>) {
    fun preview(message: String): DailyComposerCall {
        require(message.isNotBlank() && message.toByteArray(Charsets.UTF_8).size <= 1400)
        return DailyComposerCall("conversation.preview", linkedMapOf(
            "conversation_id" to group, "model" to slot, "text" to message,
            "task_id" to null, "task_head" to null, "note_ids" to emptyList<String>(),
            "history_ids" to history))
    }
    fun stage(binding: String): DailyComposerCall {
        require(Regex("[a-f0-9]{64}").matches(binding))
        return DailyComposerCall("conversation.stage", mapOf("preview_binding" to binding))
    }
    fun prepare(stage: String): DailyComposerCall {
        require(Regex("[a-f0-9]{32}").matches(stage))
        return DailyComposerCall("conversation.prepare", mapOf("stage_id" to stage,
            "conversation_id" to group, "task_id" to null, "task_head" to null))
    }
    companion object {
        /** Phase-one: a full authoritative page, no unresolved/unfinished turn, and at most the
         * latest completed exchange. Windows still checks policy, exact payload and byte budget.
         * Never silently truncate the page or fall back to another model or session.
         */
        fun fromPage(opened: OpenedDailyGroup, selectedGroup: String, completePage: Boolean,
                     rows: List<DailyHistoryRow>): DailyComposer {
            require(opened.group == selectedGroup && completePage && opened.exactRead &&
                opened.canPrepare && opened.modelSlot == "public-qwen4")
            require(rows.all { it.state == "complete" && it.model == opened.modelSlot &&
                it.request?.matches(Regex("[a-f0-9]{32}")) == true &&
                !it.text.isNullOrBlank() && !it.answer.isNullOrBlank() })
            val ids = rows.map { requireNotNull(it.request) }
            require(ids.distinct().size == ids.size)
            return DailyComposer(opened.group, requireNotNull(opened.modelSlot), ids.takeLast(1))
        }
    }
}
