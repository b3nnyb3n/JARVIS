package local.jarvis.nativeapp

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** In-memory presentation state only. No saved-state/disk persistence of drafts.
 * Configuration recreation retains this owner; process death retains only the
 * existing delivery journal. An Activity disappearing is not cancellation.
 */
class JarvisViewModel(application: Application) : AndroidViewModel(application) {
    val client = NativeClient(application)
    internal val workbench = WorkbenchPresentation()
    internal var workbenchPanel by mutableIntStateOf(0)
    private var workbenchBoundary: List<Any?>? = null
    internal fun fixtureBoundary(): List<Any?> = listOf(client.session, client.busy, client.walkthrough,
        client.position, client.snapshot.optJSONObject("project")?.optString("id"), taskId)
    internal fun visibleWorkbench(): WorkState? = workbench.state?.takeIf { workbenchBoundary == fixtureBoundary() }
    internal fun reconcileWorkbenchBoundary() {
        if (workbench.state != null && workbenchBoundary != fixtureBoundary()) closeWorkbench()
    }
    internal fun openWorkbench(held: Boolean) {
        if (client.busy || client.session != null) return
        if (workbench.open(WorkbenchFixtures.drawing(held))) {
            workbenchBoundary = fixtureBoundary(); workbenchPanel = 0
        }
    }
    internal fun closeWorkbench() { workbench.close(); workbenchBoundary = null; workbenchPanel = 0 }
    var destination by mutableIntStateOf(0)
    var stage by mutableIntStateOf(0)
    var showWorkspaceContext by mutableStateOf(true)
    val assistantScroll = LazyListState()
    val activityScroll = LazyListState()
    val settingsScroll = ScrollState(0)
    val workflowScroll = List(7) { ScrollState(0) }
    var message by mutableStateOf("")
    var taskId by mutableStateOf("")
    var preparationId by mutableStateOf("")
    var objective by mutableStateOf("")
    var nextAction by mutableStateOf("")
    var noteText by mutableStateOf("")
    var reason by mutableStateOf("")
    var model by mutableStateOf("public-codex")
    var selectedNotes by mutableStateOf(setOf<String>())
    var selectedHistory by mutableStateOf(setOf<String>())
    var allowTask by mutableStateOf(true)
    var allowNotes by mutableStateOf(true)
    var allowHistory by mutableStateOf(false)
    var evidenceNotice by mutableStateOf("")
    var endpoint by mutableStateOf("")
    var invitation by mutableStateOf("")
    var conversationTitle by mutableStateOf("")

    fun changeProvider(id: String) {
        if (model != id) { model = id; preparationId = ""; client.clearDetail() }
    }
    fun resetSelection() {
        closeWorkbench()
        taskId = ""; preparationId = ""; selectedNotes = emptySet(); selectedHistory = emptySet()
        message = ""; objective = ""; nextAction = ""; noteText = ""; reason = ""
    }
    fun loadRecorded() {
        evidenceNotice = "Loading recorded evidence; no request will be dispatched."
        client.loadWalkthrough({ getApplication<Application>().assets.open("continuity-fixture.json").use { it.readBytes() } }) {
            evidenceNotice = it
            if (client.count > 0) { resetSelection(); client.showRecorded(0); destination = 1 }
        }
    }
    override fun onCleared() { closeWorkbench(); client.close(); super.onCleared() }
}
