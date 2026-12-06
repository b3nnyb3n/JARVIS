package local.jarvis.nativeapp

internal data class AtlasMapping(val epoch:Long,val viewWidth:Int,val viewHeight:Int,val bufferWidth:Int,val bufferHeight:Int)

/** UI owns desired geometry; an ordered GL queue barrier acknowledges that exact generation. */
internal class AtlasSurfaceState {
    var epoch=0L;private set
    private var live=false
    private var visible=false
    private var vw=0;private var vh=0;private var bw=0;private var bh=0
    private var acknowledged:AtlasMapping?=null
    fun invalidate() { epoch++;acknowledged=null }
    fun created() { invalidate();live=true;bw=0;bh=0 }
    fun destroyed() { invalidate();live=false;bw=0;bh=0 }
    fun viewSize(w:Int,h:Int) { invalidate();vw=w;vh=h }
    fun bufferSize(w:Int,h:Int) { invalidate();bw=w;bh=h }
    fun visible(value:Boolean) { if(visible!=value) { invalidate();visible=value } }
    fun desired():AtlasMapping?=if(live && visible && vw>0 && vh>0 && bw>0 && bh>0)
        AtlasMapping(epoch,vw,vh,bw,bh) else null
    fun acknowledge(mapping:AtlasMapping):Boolean {
        if(mapping!=desired()) return false
        acknowledged=mapping;return true
    }
    fun ready(mapping:AtlasMapping?,glWidth:Int,glHeight:Int):Boolean = mapping!=null &&
        mapping==desired() && mapping==acknowledged && glWidth==mapping.bufferWidth && glHeight==mapping.bufferHeight
}

internal data class AtlasDemand(val epoch:Long,val serial:Long)
/** Bounded liveness, not frame/presentation timing. All calls are under the view's common lock. */
internal class AtlasLiveness {
    private var serial=0L
    private var pending:AtlasDemand?=null
    private var expired:AtlasDemand?=null
    fun request(epoch:Long):AtlasDemand=AtlasDemand(epoch,++serial).also { pending=it;expired=null }
    fun cancel() { serial++;pending=null;expired=null }
    fun current()=pending
    fun complete(ticket:AtlasDemand):Boolean {
        if(pending!=ticket) return false
        pending=null;return true
    }
    fun expire(ticket:AtlasDemand):Boolean {
        if(!complete(ticket)) return false
        expired=ticket;return true
    }
    /** Check again where the posted failure actually commits, including after a newer draw. */
    fun commitExpiry(ticket:AtlasDemand):Boolean {
        if(expired!=ticket || serial!=ticket.serial) return false
        expired=null;return true
    }
}

/** UI-thread sequence admission. Replacement frames gate new gestures, not admitted events. */
internal class AtlasGestureSession {
    var active=false;private set
    fun dispatch(start:Boolean,terminal:Boolean,ready:Boolean,deliver:()->Unit,finish:()->Unit):Boolean {
        if(start) {
            if(active || !ready) return false
            active=true
        }
        if(!active) return false
        // End before callbacks so lifecycle changes during delivery cannot cancel it twice.
        if(terminal) active=false
        try { deliver() } finally { if(terminal) finish() }
        return true
    }
    fun cancel(deliverCancel:()->Unit,finish:()->Unit)=dispatch(false,true,false,deliverCancel,finish)
}
