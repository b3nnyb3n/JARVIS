package local.jarvis.nativeapp

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

/** Reads the existing client snapshot. No connection, effect, observation loop or second owner. */
@Composable internal fun WorkspaceSupport(owner: JarvisViewModel, modifier: Modifier = Modifier) {
    val client = owner.client
    val task = client.taskRows.find { it.optString("id") == owner.taskId }
    Surface(modifier, tonalElevation = 2.dp, shape = MaterialTheme.shapes.medium) {
        Column(Modifier.padding(16.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            val fixture = owner.visibleWorkbench()
            if (fixture != null && owner.destination == 1) {
                WorkbenchInspector(fixture, owner.workbench::select,owner::openDocument)
                TextButton(onClick = { owner.showWorkspaceContext = false }) { Text("Hide supporting pane") }
                return@Column
            }
            Text("Workspace context", style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
            Text(if (client.walkthrough) "Recorded evidence · no live connection" else "Last retained state · refresh in Work or Activity")
            HorizontalDivider()
            Text("Project", style = MaterialTheme.typography.labelLarge)
            Text(client.snapshot.optJSONObject("project")?.optString("name")?.ifBlank { "No project selected" } ?: "No project selected")
            Text("Selected task", style = MaterialTheme.typography.labelLarge)
            Text(task?.optString("objective") ?: "Select a task in Work")
            task?.let {
                Text("State: ${it.optString("state")}")
                Text("Next: ${it.optString("next_action")}")
            }
            Text("Context selection", style = MaterialTheme.typography.labelLarge)
            Text("${owner.selectedNotes.size} reviewed notes · ${owner.selectedHistory.size} history exchanges")
            Text("Selected route: ${owner.model}")
            Text("Execution held. A returned response and a completed task are separate.")
            TextButton(onClick = { owner.showWorkspaceContext = false }) { Text("Hide supporting pane") }
        }
    }
}

@Composable internal fun WorkspaceAttention(attention: DeliveryAttention, openActivity: () -> Unit) {
    // Always outside optional panes and scrolling content. Navigation never inspects/replays a command.
    if (attention.phase != DeliveryPhase.NONE) {
        Surface(color = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(attention.message, Modifier.weight(1f).padding(vertical = 8.dp), maxLines = 2,
                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                TextButton(onClick = openActivity) { Text("Activity", maxLines = 1) }
            }
        }
    }
}
