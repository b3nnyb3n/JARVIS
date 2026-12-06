@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package local.jarvis.nativeapp

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.layout.SubcomposeLayout
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlin.math.roundToInt

@Composable internal fun AtlasPanel(owner:JarvisViewModel,state:WorkState,supportingInspector:Boolean) {
    val scene=remember(state) { AtlasScene.from(state) }
    var surface by remember { mutableStateOf<AtlasSurface?>(null) }
    var failed by remember(state.generation) { mutableStateOf(false) }
    var labelled by remember { mutableStateOf<AtlasFrame?>(null) }
    var focusLabel by remember(state.generation) { mutableStateOf<String?>(null) }
    LaunchedEffect(scene?.scope,scene?.selectedId) { focusLabel=null }
    val input=LocalInputModeManager.current
    val select by rememberUpdatedState<(AtlasScope,String)->Unit>({scope,id ->
        owner.inspectAtlas(scope,id,supportingInspector,input.inputMode==InputMode.Keyboard)
    })
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    DisposableEffect(surface,lifecycle) {
        val target=surface
        fun update() { target?.host(lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) }
        val observer=LifecycleEventObserver { _,_ -> update() }
        lifecycle.addObserver(observer);update()
        onDispose { lifecycle.removeObserver(observer);target?.host(false) }
    }
    Column(verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text("Native 3D System Atlas",style=MaterialTheme.typography.titleLarge)
        Text("Recorded relationships. Drag to orbit; pinch to zoom. Select an object to open its shared inspector.")
        if(scene!=null && !failed) {
            Box(Modifier.fillMaxWidth().height(360.dp).clipToBounds()) {
                AndroidView(factory={context ->
                    AtlasSurface(context,selected={scope,id -> select(scope,id)},
                        unavailable={failed=true;labelled=null},rendered={labelled=it},
                        initialCamera=owner.atlasCamera,fitInitially=owner.atlasCameraFresh,
                        cameraChanged={owner.atlasCamera=it;owner.atlasCameraFresh=false})
                        .also { surface=it;it.updateScene(scene) }
                },update={it.updateScene(scene)},onRelease={it.release();if(surface===it) surface=null;labelled=null},
                    modifier=Modifier.fillMaxSize().onGloballyPositioned { coordinates ->
                        val bounds=coordinates.boundsInWindow()
                        surface?.viewportVisible(bounds.width>0f && bounds.height>0f)
                    })
                val frame=labelled
                if(frame!=null && frame.scene==scene) MeasuredAtlasLabels(frame,state) { surface?.selectLabel(frame,it) }
            }
            val ready=labelled!=null
            FlowRow(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                val focusFrame=labelled?.takeIf { it.scene==scene && it.scene.selectedId!=null }
                OutlinedButton(enabled=focusFrame!=null,onClick={
                    if(focusFrame!=null && atlasFocusAllowed(focusFrame,owner.visibleWorkbench()) && surface?.focusView(focusFrame,false)==true) focusLabel="Selected object"
                }) { Text("Focus selected") }
                OutlinedButton(enabled=focusFrame!=null,onClick={
                    if(focusFrame!=null && atlasFocusAllowed(focusFrame,owner.visibleWorkbench()) && surface?.focusView(focusFrame,true)==true) focusLabel="Selected object and recorded neighbours"
                }) { Text("Focus related") }
                val restoreFrame=labelled?.takeIf { it.scene==scene }
                TextButton(enabled=restoreFrame!=null,onClick={
                    if(restoreFrame!=null && atlasFocusAllowed(restoreFrame,owner.visibleWorkbench()) && surface?.restoreOverview(restoreFrame)==true) focusLabel=null
                }) { Text("Restore overview") }
            }
            Text("${focusLabel?.let { "Focus: $it" } ?: "Overview / free camera"} · ${scene.nodes.size} objects · ${scene.relations.size} recorded relationships retained")
            FlowRow(horizontalArrangement=Arrangement.spacedBy(4.dp)) {
                val controls=listOf<Pair<String,(AtlasCamera)->AtlasCamera>>(
                    "Orbit left" to {it.orbit(-.18f,0f)},"Orbit right" to {it.orbit(.18f,0f)},
                    "Orbit up" to {it.orbit(0f,.15f)},"Orbit down" to {it.orbit(0f,-.15f)},
                    "Zoom in" to {it.zoom(.85f)},"Zoom out" to {it.zoom(1.18f)},
                    "Pan left" to {it.pan(-.6f,0f)},"Pan right" to {it.pan(.6f,0f)},
                    "Pan up" to {it.pan(0f,.6f)},"Pan down" to {it.pan(0f,-.6f)})
                controls.forEach { (label,change) -> TextButton(enabled=ready,onClick={surface?.changeCamera(change)}) { Text(label) } }
                OutlinedButton(enabled=ready,onClick={surface?.resetView();focusLabel=null}) { Text("Reset view") }
            }
        } else Text("3D surface unavailable. The entity list and shared inspector remain available.")
        Text("Blue: source binding · purple: route binding · grey: task association · amber: supersedes. Arrows show recorded relation direction, not live traffic.")
        Text("Current drawing: ${state.fixture.entities.single { it.id==state.currentSourceId }.label}. Muted drawing: historical. Amber preparation: held without an answer. Task remains ${state.fixture.taskState}.")
        Text("Presentation timing unavailable. No device performance or live activity is inferred.")
        OutlinedButton(onClick={owner.workbenchPanel=1},modifier=workReturnFocus(owner,"atlas-entities")) { Text("Open accessible entities and relationships") }
        state.fixture.entities.filter { it.kind=="drawing" }.forEach { entity ->
            TextButton(onClick={owner.workbench.currentDrawing(entity.id)}) { Text("Set current: ${entity.label}") }
        }
    }
}

@Composable private fun MeasuredAtlasLabels(frame:AtlasFrame,state:WorkState,select:(String)->Unit) {
    SubcomposeLayout(Modifier.fillMaxSize().clipToBounds()) { constraints ->
        val width=constraints.maxWidth;val height=constraints.maxHeight
        if(width!=frame.viewWidth || height!=frame.viewHeight) layout(width,height) {} else {
            val controls=frame.scene.nodes.associate { node ->
                val short=when(node.id.substringAfterLast('/')) {
                    "prep-a"->"Prep A";"prep-b"->"Prep B";"route-a"->"Route A";"route-b"->"Route B"
                    "drawing-r1"->"Drawing R1";"drawing-r2"->"Drawing R2";"project"->"Project";else->"Task"
                }
                val prep=state.fixture.preparations.find { it.id==node.id }
                val roles=listOfNotNull(if(state.a?.id==node.id) "A" else null,if(state.b?.id==node.id) "B" else null)
                val text=listOfNotNull(if(state.selectedId==node.id) "Selected" else null,short,
                    prep?.result?.name?.lowercase(),
                    if(node.id.endsWith("drawing-r1") || node.id.endsWith("drawing-r2")) if(node.id==state.currentSourceId) "current" else "historical" else null,
                    if(roles.isNotEmpty()) "slot ${roles.joinToString(" + ")}" else null).joinToString(" · ")
                node.id to subcompose(node.id) {
                    TextButton(onClick={select(node.id)},colors=ButtonDefaults.textButtonColors(containerColor=MaterialTheme.colorScheme.surface)) {
                        Text(text,style=MaterialTheme.typography.labelSmall)
                    }
                }.single().measure(Constraints(maxWidth=width,maxHeight=height))
            }
            val placed=atlasLabels(frame,controls.map { (id,p)->AtlasLabelSize(id,p.width,p.height) },4.dp.toPx())
            layout(width,height) { placed.forEach { (id,r) -> controls.getValue(id).place(r.left.roundToInt(),r.top.roundToInt()) } }
        }
    }
}
