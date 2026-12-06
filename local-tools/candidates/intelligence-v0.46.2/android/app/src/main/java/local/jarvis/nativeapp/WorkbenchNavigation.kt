package local.jarvis.nativeapp

/** Process-only return address. Never resolve a stale address to a replacement entity or slot. */
internal data class WorkReturnAnchor(val fixtureId:String,val generation:Long,val panel:Int,
    val control:String,val entityId:String?=null,val slot:Int?=null,val keyboard:Boolean=false,
    val documentSource:DocumentSource?=null,val documentPreparation:String?=null) {
    fun valid(s:WorkState,document:DocumentRequest?=null)=fixtureId==s.fixture.id && generation==s.generation && panel in listOf(0,1,3,4) &&
        (panel!=4 || (document!=null && documentSource==document.source && documentPreparation==document.preparation && DocumentScope.of(s)==document.scope)) &&
        (entityId==null || s.fixture.entities.any { it.id==entityId }) &&
        (slot==null || (slot in 0..1 && s.pin(slot)?.id==entityId))
    fun itemIndex(s:WorkState)=when {
        control=="atlas-entities" -> 1
        control.startsWith("document-") -> 1
        control.startsWith("inspect-") -> 2
        control.startsWith("entity:") -> 2+s.fixture.entities.indexOfFirst { it.id==entityId }.coerceAtLeast(0)
        else -> 0
    }
}
internal fun inspectorDestination(origin:Int,supportingInspector:Boolean)=if(supportingInspector && origin!=2) origin else 2
internal fun returnAnchor(saved:WorkReturnAnchor?,state:WorkState,document:DocumentRequest?=null):WorkReturnAnchor =
    saved?.takeIf { it.valid(state,document) } ?: WorkReturnAnchor(state.fixture.id,state.generation,0,"compare",keyboard=saved?.keyboard==true)
