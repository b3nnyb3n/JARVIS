@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package local.jarvis.nativeapp

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable internal fun DocumentPanel(owner:JarvisViewModel,state:WorkState,supportingInspector:Boolean) {
    val model=owner.document
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    val input=LocalInputModeManager.current
    val images=owner.documentImages
    DisposableEffect(lifecycle,owner.documentNavigationEpoch) {
        fun update() { model.host(lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED));images.request(model.request?.takeIf(model::owns)) }
        val observer=LifecycleEventObserver { _,_ -> update() };lifecycle.addObserver(observer);update()
        onDispose { lifecycle.removeObserver(observer);model.host(false);images.request(null) }
    }
    val r=model.request
    LaunchedEffect(r) { images.request(r?.takeIf(model::owns)) }
    LaunchedEffect(state) { model.reconcile() }
    Column(verticalArrangement=Arrangement.spacedBy(8.dp)) {
        Text("Drawing and pen workspace",style=MaterialTheme.typography.titleLarge,modifier=Modifier.semantics { heading() })
        Text("Bundled synthetic drawings. Marks are drafts in memory; no model run, file import, export or transmission.")
        FlowRow {
            state.fixture.entities.filter { it.kind=="drawing" }.forEach { e -> TextButton(onClick={owner.openDocument(e.id)}) { Text("Open ${e.label}") } }
            state.fixture.preparations.forEach { p -> TextButton(onClick={owner.openDocument(p.id)}) { Text("Open source of ${p.id.substringAfterLast('/')}") } }
        }
        if(r==null) Text("Choose a source above.") else {
            Text("Viewing ${r.source.revision} (${if(r.source.id==state.currentSourceId)"current" else "historical"}) · Current ${DocumentSources.resolve(state,state.currentSourceId)?.first?.revision} · Page 1")
            Text("${r.source.id}\nSHA-256 ${r.source.sha256}")
            r.preparation?.let { id -> state.fixture.preparations.find { it.id==id }?.let { p ->
                Text("Linked ${p.id.substringAfterLast('/')} · ${p.result.name.lowercase()} · ${p.answer ?: "No answer exists"}")
                Text("Recorded answer stays attached to ${p.sourceRevision} / ${p.region}, including a conflicting answer.")
            } }
            Text(images.status)
            val active=model.active;val marks=model.marks;val transform=model.transform;val selected=model.selectedRegion
            val inputVersion=model.inputVersion;val usage=model.usage
            AndroidView(factory={DocumentSurface(it,owner)},update={
                // Reads drive invalidation for immutable presentation state changes.
                inputVersion;active;marks;transform;selected;images.bitmap;it.refresh()
            },onRelease={model.cancel()},modifier=Modifier.fillMaxWidth().height(360.dp).clipToBounds())
            // Feedback below the fixed canvas cannot move the input surface when a warning wraps.
            Text(model.notice,modifier=Modifier.semantics { liveRegion=LiveRegionMode.Polite })
            Text(if(model.lastInputIssue.isEmpty()) "Input feedback appears here." else "Last input issue: ${model.lastInputIssue}",
                modifier=Modifier.semantics { liveRegion=LiveRegionMode.Polite })
            FlowRow(horizontalArrangement=Arrangement.spacedBy(4.dp)) {
                DocumentMode.entries.forEach { mode -> FilterChip(selected=model.mode==mode,onClick={model.changeMode(mode)},label={Text(when(mode) {
                    DocumentMode.VIEW->"View only";DocumentMode.REGION->"Select region";DocumentMode.INK->"Draw ink" })}) }
            }
            OutlinedButton(enabled=model.canUndo(r),onClick={model.undoLastMark(r)}) { Text("Undo last mark · ${r.source.revision}") }
            Text("Choose a mode, then drag on the drawing. Up to 4,096 retained samples per stroke. At a limit the visible prefix is kept; lift to retain it as a truncated draft.")
            Text(active?.takeIf { it.binding.mode==DocumentMode.INK }?.let {
                "Active stroke: ${it.buffer.size} / ${it.capacity} ${DocumentPresentation.sampleLabel(it.binding.originalSamples)} samples${if(it.truncated) " · truncated" else ""}"
            } ?: "No active stroke. View controls also work without a pen.")
            FlowRow {
                TextButton(onClick={model.changeTransform(model.transform.copy(zoom=1f,turn=0))}) { Text("Fit page") }
                TextButton(enabled=transform.zoom<4f,onClick={model.changeTransform(model.transform.copy(zoom=(transform.zoom*1.5f).coerceAtMost(4f)))}) { Text("Zoom in") }
                TextButton(enabled=transform.zoom>1f,onClick={model.changeTransform(model.transform.copy(zoom=(transform.zoom/1.5f).coerceAtLeast(1f)))}) { Text("Zoom out") }
                TextButton(onClick={model.changeTransform(model.transform.copy(turn=(transform.turn+1)%4))}) { Text("Rotate 90 degrees") }
            }
            Text("Regions and annotations",style=MaterialTheme.typography.titleMedium)
            OutlinedButton(onClick={model.originalCallout()},modifier=workReturnFocus(owner,"document-callout")) { Text("Select original dimension-callout · ${r.source.revision} · ${if(r.source.revision=="R1")"40" else "48"} mm") }
            Text("Original source rectangle: (170, 190) to (630, 332), unrotated pixels.")
            model.displayedMarks().forEach { m ->
                TextButton(onClick={model.selectMark(m.id)}) { Text(if(m.region!=null) "Draft region ${m.id}: (${m.region.left}, ${m.region.top}) to (${m.region.right}, ${m.region.bottom})" else "Draft ink ${m.id}: ${m.samples.size} ${DocumentPresentation.sampleLabel(m.originalSamples)} samples · ${m.source.revision}${if(m.truncated) " · truncated: ${DocumentPresentation.limitLabel(m.limit!!)}" else ""}") }
            }
            OutlinedButton(onClick={owner.inspectWorkbench(r.preparation ?: r.source.id,supportingInspector,"document-callout",input.inputMode==InputMode.Keyboard)},
                modifier=workReturnFocus(owner,"document-inspect")) { Text("Inspect linked ${if(r.preparation==null)"drawing" else "preparation"}") }
            Text("${usage.strokes} / 8 strokes · ${usage.regions} / 8 regions · ${usage.samples} / 12,288 ink samples · ${usage.bytes} / 262,144 draft bytes across this fixture. Other revisions' marks remain attached to their original source.")
        }
    }
}
