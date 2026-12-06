package local.jarvis.nativeapp

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** In-memory presentation state only. No saved-state/disk persistence of drafts.
 * Configuration recreation retains this owner; process death retains only the
 * existing delivery journal. An Activity disappearing is not cancellation.
 */
class JarvisViewModel(application: Application) : AndroidViewModel(application) {
    val client = NativeClient(application)
    internal val workbench = WorkbenchPresentation()
    internal var documentNavigationEpoch by mutableLongStateOf(0L); private set
    internal val document = DocumentPresentation({ visibleWorkbench() }, {
        documentNavigationEpoch.takeIf { destination==1 && workbenchPanel==4 }
    })
    internal val documentImages = DocumentImages(application,document)
    internal fun openDocument(id:String) {
        if(visibleWorkbench()==null) return
        workbenchPanel=4
        if(document.open(id)) { workbench.select(id);workbenchFocus=null }
    }
    private var panelState by mutableIntStateOf(0)
    internal var workbenchPanel:Int
        get()=panelState
        set(value) { if(value!=panelState) { invalidateDocumentNavigation();panelState=value } }
    private fun invalidateDocumentNavigation() {
        documentNavigationEpoch++
        document.host(false)
        documentImages.request(null)
    }
    private var workbenchReturn:WorkReturnAnchor? = null
    internal var workbenchFocus by mutableStateOf<WorkReturnAnchor?>(null)
    internal var atlasCamera = AtlasCamera()
    internal var atlasCameraFresh = true
    internal var workbenchScroll = List(5) { LazyListState() }; private set
    internal fun inspectWorkbench(id:String,support:Boolean,control:String,keyboard:Boolean,slot:Int?=null) {
        val state=visibleWorkbench() ?: return
        if(workbench.select(id)) showInspector(state,support,control,keyboard,id,slot)
    }
    internal fun inspectAtlas(scope:AtlasScope,id:String,support:Boolean,keyboard:Boolean) {
        val state=visibleWorkbench() ?: return
        if(workbench.selectAtlas(scope,id)) showInspector(state,support,"atlas-entities",keyboard,id)
    }
    internal fun openInspector(keyboard:Boolean) {
        val state=visibleWorkbench() ?: return
        if(workbenchPanel!=2) showInspector(state,false,"inspector",keyboard)
    }
    private fun showInspector(state:WorkState,support:Boolean,control:String,keyboard:Boolean,id:String?=null,slot:Int?=null) {
        workbenchFocus=null
        val destination=inspectorDestination(workbenchPanel,support)
        if(destination==2 && workbenchPanel!=2) {
            workbenchReturn=WorkReturnAnchor(state.fixture.id,state.generation,workbenchPanel,control,id,slot,keyboard,
                document.request?.source.takeIf { workbenchPanel==4 },document.request?.preparation.takeIf { workbenchPanel==4 })
        }
        workbenchPanel=destination
    }
    internal fun returnFromInspector() {
        val state=visibleWorkbench() ?: return
        val anchor=returnAnchor(workbenchReturn,state,document.request)
        workbenchPanel=anchor.panel;workbenchFocus=anchor.takeIf { it.keyboard };workbenchReturn=null
    }
    private fun resetWorkbenchNavigation() {
        workbenchPanel=0;workbenchReturn=null;workbenchFocus=null
        atlasCamera=AtlasCamera();atlasCameraFresh=true;workbenchScroll=List(5) { LazyListState() }
        document.close();documentImages.request(null)
    }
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
            workbenchBoundary = fixtureBoundary(); resetWorkbenchNavigation()
        }
    }
    internal fun closeWorkbench() { workbench.close(); workbenchBoundary = null; resetWorkbenchNavigation() }
    private var destinationState by mutableIntStateOf(4)
    var destination:Int
        get()=destinationState
        set(value) { if(value!=destinationState) { invalidateDocumentNavigation();destinationState=value } }
    var stage by mutableIntStateOf(0)
    var showWorkspaceContext by mutableStateOf(true)
    val assistantScroll = LazyListState()
    val workspaceScroll = LazyListState()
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

    internal fun jumpScope() = JumpScope(documentNavigationEpoch, visibleWorkbench()?.let(AtlasScope::of),
        fixtureBoundary() + listOf(client.snapshot,client.detail,client.lastOperation,client.conversationId,model,stage))
    internal fun newJump(): ScopedJump {
        val state=visibleWorkbench()
        val targets=listOf("Assistant","Work","Activity","Settings","Workspace").mapIndexed { i,label ->
            JumpTarget("destination-$i",label,"Workspace view",i)
        }.toMutableList()
        if(state==null) listOf("Project","Task","Context","Preparation","Approval","Result","Resume").forEachIndexed { i,label ->
            targets+=JumpTarget("workflow-$i",label,"Work stage",1,stage=i)
        } else {
            listOf("Compare","Entities","Inspector","3D Atlas","Drawing and pen").forEachIndexed { i,label ->
                targets+=JumpTarget("panel-$i",label,"Recorded ${state.fixture.id}",1,panel=i)
            }
            state.fixture.entities.take(128).forEach {
                targets+=JumpTarget("entity-${it.id}",it.label,"Recorded ${it.kind} · ${state.fixture.id}",1,entity=it.id)
            }
        }
        return ScopedJump(jumpScope(),targets)
    }
    internal fun activateJump(session:ScopedJump,target:JumpTarget,keyboard:Boolean):Boolean {
        val accepted=session.activate(jumpScope(),target) ?: return false
        if(accepted.entity!=null) {
            val scope=session.scope.fixture ?: return false
            val state=visibleWorkbench() ?: return false
            if(AtlasScope.of(state)!=scope || !workbench.selectAtlas(scope,accepted.entity)) return false
            destination=1
            showInspector(state,false,WORKBENCH_JUMP_RETURN_CONTROL,keyboard,accepted.entity)
        } else {
            destination=accepted.destination
            accepted.stage?.let { stage=it }
            accepted.panel?.let { panel ->
                val state=visibleWorkbench() ?: return false
                if(panel==4 && document.request==null) openDocument(state.currentSourceId) else workbenchPanel=panel
            }
        }
        return true
    }
    internal fun openWorkflowPreview() {
        if(client.displayedOperation=="conversation.preview") destination=0
        else if(visibleWorkbench()==null && client.displayedOperation=="context.preview") { destination=1;stage=2 }
    }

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
    override fun onCleared() { closeWorkbench(); documentImages.close(); client.close(); super.onCleared() }
}
