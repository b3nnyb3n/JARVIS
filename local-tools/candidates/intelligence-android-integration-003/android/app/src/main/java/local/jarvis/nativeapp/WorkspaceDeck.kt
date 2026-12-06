package local.jarvis.nativeapp

import java.util.Locale

internal const val WORKBENCH_JUMP_RETURN_CONTROL = "compare"
internal fun workspaceDisplayedOperation(recorded:Boolean, live:String, recordedCommand:String?):String =
    if(recorded) recordedCommand.orEmpty() else live

/** Local addresses only. No action/command names, transport or context payloads. */
internal data class JumpTarget(val id: String, val label: String, val kind: String,
    val destination: Int, val stage: Int? = null, val panel: Int? = null, val entity: String? = null)
internal data class JumpScope(val epoch: Long, val fixture: AtlasScope?, val boundary: List<Any?>)

internal class ScopedJump(val scope: JumpScope, targets: List<JumpTarget>) {
    val targets = targets.take(160).distinctBy { it.id }.toList()
    private var consumed = false
    fun search(query: String): List<JumpTarget> {
        val q = query.take(96).trim().lowercase(Locale.ROOT)
        return targets.mapNotNull { target ->
            val label = target.label.lowercase(Locale.ROOT)
            val text = "${target.label} ${target.kind} ${target.entity.orEmpty()}".lowercase(Locale.ROOT)
            val rank = when { q.isEmpty() -> 3; label == q -> 0; label.startsWith(q) -> 1; text.contains(q) -> 2; else -> return@mapNotNull null }
            Triple(rank, target.label, target)
        }.sortedWith(compareBy<Triple<Int, String, JumpTarget>> { it.first }.thenBy { it.second }.thenBy { it.third.id })
            .take(12).map { it.third }
    }
    fun activate(current: JumpScope, target: JumpTarget): JumpTarget? {
        if (consumed || current != scope || target !in targets) return null
        consumed = true
        return target
    }
}

internal data class ReviewRow(val label: String, val a: String, val b: String) {
    val matches: Boolean get() = a == b
}
internal data class RecordedPassport(val route:WorkEntity,val revisions:List<String>,val preparationIds:List<String>)
internal fun recordedPassport(state:WorkState,routeId:String):RecordedPassport? {
    val route=state.fixture.entities.find { it.id==routeId && it.kind=="route" } ?: return null
    val linked=state.fixture.preparations.filter { it.routeId==routeId }
    return RecordedPassport(route,linked.map { it.routeRevision }.distinct(),linked.map { it.id })
}
internal fun comparisonReview(a: WorkPreparation, b: WorkPreparation): List<ReviewRow> = listOf(
    ReviewRow("Request", a.requestId, b.requestId),
    ReviewRow("Source and revision", "${a.sourceId} · ${a.sourceRevision}", "${b.sourceId} · ${b.sourceRevision}"),
    ReviewRow("Source region", a.region, b.region),
    ReviewRow("Associated task", "${a.taskId} · ${a.taskRevision}", "${b.taskId} · ${b.taskRevision}"),
    ReviewRow("Task included in context", if(a.taskInContext) "Yes" else "No", if(b.taskInContext) "Yes" else "No"),
    ReviewRow("Route and revision", "${a.routeId} · ${a.routeRevision}", "${b.routeId} · ${b.routeRevision}"),
    ReviewRow("Result", a.result.name.lowercase(), b.result.name.lowercase()),
)

/** Only actual incident relationships are used. No synthetic adjacency or geometry changes. */
internal fun atlasFocusNodes(scene: AtlasScene, related: Boolean): List<AtlasNode> {
    val id = scene.selectedId ?: return emptyList()
    if (scene.nodes.none { it.id == id }) return emptyList()
    val ids = mutableSetOf(id)
    if (related) scene.relations.filter { it.from == id || it.to == id }.forEach { ids += it.from; ids += it.to }
    return scene.nodes.filter { it.id in ids }
}
internal fun atlasFocusAllowed(frame:AtlasFrame, current:WorkState?):Boolean = current!=null &&
    AtlasScope.of(current)==frame.scene.scope && current.selectedId==frame.scene.selectedId
internal fun AtlasCamera.focus(nodes: List<AtlasNode>, width: Int, height: Int): AtlasCamera {
    if (nodes.isEmpty() || width <= 0 || height <= 0) return this
    val center = AtlasVec(
        (nodes.minOf { it.center.x-it.half.x } + nodes.maxOf { it.center.x+it.half.x }) / 2,
        (nodes.minOf { it.center.y-it.half.y } + nodes.maxOf { it.center.y+it.half.y }) / 2,
        (nodes.minOf { it.center.z-it.half.z } + nodes.maxOf { it.center.z+it.half.z }) / 2)
    return copy(target=center, distance=6f).fit(nodes,width,height)
}
