package local.jarvis.nativeapp

import kotlin.math.*

internal data class AtlasVec(val x: Float, val y: Float, val z: Float) {
    operator fun plus(b: AtlasVec) = AtlasVec(x+b.x,y+b.y,z+b.z)
    operator fun minus(b: AtlasVec) = AtlasVec(x-b.x,y-b.y,z-b.z)
    operator fun times(s: Float) = AtlasVec(x*s,y*s,z*s)
    fun dot(b: AtlasVec) = x*b.x+y*b.y+z*b.z
    fun cross(b: AtlasVec) = AtlasVec(y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x)
    fun unit(): AtlasVec { val length=sqrt(dot(this)); return if(length>0.00001f) this*(1f/length) else this }
}

internal data class AtlasScope(val fixtureId: String, val generation: Long, val projectId: String,
    val taskId: String, val taskRevision: String, val drawingEpoch: Long, val currentSourceId: String,
    val entityIds: List<String>) {
    companion object {
        fun of(s: WorkState) = AtlasScope(s.fixture.id,s.generation,s.fixture.projectId,s.fixture.taskId,
            s.fixture.taskRevision,s.drawingEpoch,s.currentSourceId,s.fixture.entities.map { it.id })
    }
}
internal data class AtlasNode(val id: String, val center: AtlasVec, val half: AtlasVec, val colour: AtlasVec)
internal data class AtlasScene(val scope: AtlasScope, val nodes: List<AtlasNode>, val relations: List<WorkRelation>, val selectedId: String?) {
    companion object {
        /** Stable locally authored geometry from research024; never deserialize a remote scene. */
        fun from(s: WorkState): AtlasScene? {
            val positions=mapOf("project" to AtlasVec(0f,3.6f,-.5f), "task" to AtlasVec(0f,1.5f,0f),
                "drawing-r1" to AtlasVec(-1.7f,0f,3.6f), "drawing-r2" to AtlasVec(1.7f,0f,4.5f),
                "route-a" to AtlasVec(-4f,0f,-3f), "route-b" to AtlasVec(4f,0f,-3f),
                "prep-a" to AtlasVec(-2.6f,1f,0f), "prep-b" to AtlasVec(2.6f,1f,0f))
            if(s.fixture.entities.size!=8 || s.fixture.relations.size!=7) return null
            val nodes=s.fixture.entities.map { e ->
                val position=positions[e.id.substringAfterLast('/')] ?: return null
                val p=s.fixture.preparations.find { it.id==e.id }
                val colour=when {
                    p?.result==ResultKind.HELD -> AtlasVec(.95f,.63f,.18f)
                    p!=null -> AtlasVec(.34f,.76f,.66f)
                    e.kind=="drawing" && e.id!=s.currentSourceId -> AtlasVec(.48f,.53f,.65f)
                    e.kind=="drawing" -> AtlasVec(.35f,.72f,1f)
                    e.kind=="route" -> AtlasVec(.69f,.53f,.91f)
                    else -> AtlasVec(.40f,.69f,.90f)
                }
                val half=when(e.kind) {
                    "drawing" -> AtlasVec(.85f,.12f,.65f)
                    "preparation" -> AtlasVec(.55f,.32f,.42f)
                    "route" -> AtlasVec(.45f,.65f,.45f)
                    else -> AtlasVec(.45f,.45f,.45f)
                }
                AtlasNode(e.id,position,half,colour)
            }
            return AtlasScene(AtlasScope.of(s),nodes,s.fixture.relations.toList(),s.selectedId)
        }
    }
}

internal data class AtlasCamera(val yaw: Float=0f, val pitch: Float=atan2(12.8f,9.5f), val distance: Float=hypot(12.8f,9.5f),
    val target: AtlasVec=AtlasVec(0f,1.2f,.5f)) {
    val eye: AtlasVec get()=target+AtlasVec(sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch))*distance
    val forward: AtlasVec get()=(target-eye).unit()
    val right: AtlasVec get()=forward.cross(AtlasVec(0f,1f,0f)).unit()
    val up: AtlasVec get()=right.cross(forward).unit()
    fun orbit(dx: Float,dy: Float)=copy(yaw=(yaw+dx)%(2f*PI.toFloat()),pitch=(pitch+dy).coerceIn(-1.25f,1.25f))
    fun zoom(factor: Float)=if(factor.isFinite()&&factor>0f) copy(distance=(distance*factor).coerceIn(6f,36f)) else this
    fun pan(dx: Float,dy: Float): AtlasCamera {
        val p=target+right*dx+up*dy
        return copy(target=AtlasVec(p.x.coerceIn(-8f,8f),p.y.coerceIn(-5f,9f),p.z.coerceIn(-8f,8f)))
    }
    /** Fit actual box corners on initial/reset only; deliberate orbit/zoom is never undone. */
    fun fit(nodes:List<AtlasNode>,width:Int,height:Int):AtlasCamera {
        if(width<=0 || height<=0) return this
        val half=tan(PI.toFloat()/8f);val aspect=width.toFloat()/height
        var needed=6f
        for(n in nodes) for(x in listOf(-1f,1f)) for(y in listOf(-1f,1f)) for(z in listOf(-1f,1f)) {
            val p=n.center+AtlasVec(n.half.x*x,n.half.y*y,n.half.z*z)-target
            needed=max(needed,abs(p.dot(right))/(half*aspect*.78f)-p.dot(forward))
            needed=max(needed,abs(p.dot(up))/(half*.78f)-p.dot(forward))
        }
        return copy(distance=max(distance,needed).coerceAtMost(36f))
    }
    fun ray(x: Float,y: Float,width: Int,height: Int): AtlasVec {
        val half=tan(PI.toFloat()/8f)
        return (forward+right*((2f*x/width-1f)*width/height*half)+up*((1f-2f*y/height)*half)).unit()
    }
}

internal data class AtlasFrameKey(val scope: AtlasScope, val surface: Long, val viewport: Long, val camera: Long,val sceneEpoch:Long=0)
internal data class AtlasPickTicket(val frame: AtlasFrameKey,val interaction: Long)

/** One synchronization point for GL/UI transitions; no queue and no reused numeric entity IDs. */
internal class AtlasPickGate {
    private var current: AtlasFrameKey?=null
    private var active=false
    private var serial=0L
    @Synchronized fun update(key: AtlasFrameKey?,visible: Boolean) {
        if(key!=current || visible!=active) serial++
        current=key;active=visible
    }
    @Synchronized fun cancelInteraction() { serial++ }
    @Synchronized fun begin(frame: AtlasFrameKey): AtlasPickTicket? {
        serial++
        return if(active && frame==current) AtlasPickTicket(frame,serial) else null
    }
    @Synchronized fun accept(ticket: AtlasPickTicket): Boolean {
        if(!active || ticket.frame!=current || ticket.interaction!=serial) return false
        serial++
        return true
    }
}

internal data class AtlasFrame(val scene: AtlasScene,val camera: AtlasCamera,val key: AtlasFrameKey,val width: Int,val height: Int,
    val viewWidth:Int=width,val viewHeight:Int=height) {
    fun project(point: AtlasVec): Pair<Float,Float>? {
        if(width<=0 || height<=0 || viewWidth<=0 || viewHeight<=0) return null
        val delta=point-camera.eye;val depth=delta.dot(camera.forward)
        if(!depth.isFinite() || depth<.1f || depth>100f) return null
        val half=tan(PI.toFloat()/8f)
        val x=(1f+delta.dot(camera.right)/(depth*half*width/height))*viewWidth*.5f
        val y=(1f-delta.dot(camera.up)/(depth*half))*viewHeight*.5f
        return if(x in 0f..viewWidth.toFloat() && y in 0f..viewHeight.toFloat()) x to y else null
    }
    fun boxBounds(node:AtlasNode):AtlasRect? {
        val corners=ArrayList<Pair<Float,Float>>(8)
        for(x in listOf(-1f,1f)) for(y in listOf(-1f,1f)) for(z in listOf(-1f,1f)) {
            corners+=project(node.center+AtlasVec(node.half.x*x,node.half.y*y,node.half.z*z)) ?: return null
        }
        return AtlasRect(corners.minOf { it.first },corners.minOf { it.second },corners.maxOf { it.first },corners.maxOf { it.second })
    }
    /** Ray / axis-aligned rendered box intersection, nearest positive depth, not screen-circle guessing. */
    fun pick(x: Float,y: Float): String? {
        if(width<=0 || height<=0 || viewWidth<=0 || viewHeight<=0 || x !in 0f..viewWidth.toFloat() || y !in 0f..viewHeight.toFloat()) return null
        val origin=camera.eye;val ray=camera.ray(x*width/viewWidth,y*height/viewHeight,width,height)
        val forwardDistance=ray.dot(camera.forward)
        if(!forwardDistance.isFinite() || forwardDistance<=0f) return null
        val clippedNear=.1f/forwardDistance;val clippedFar=100f/forwardDistance
        fun distance(node: AtlasNode): Float? {
            var near=clippedNear;var far=clippedFar
            val o=floatArrayOf(origin.x,origin.y,origin.z)
            val d=floatArrayOf(ray.x,ray.y,ray.z)
            val c=floatArrayOf(node.center.x,node.center.y,node.center.z)
            val h=floatArrayOf(node.half.x,node.half.y,node.half.z)
            for(i in 0..2) {
                if(abs(d[i])<.000001f) { if(o[i]<c[i]-h[i] || o[i]>c[i]+h[i]) return null }
                else { val a=(c[i]-h[i]-o[i])/d[i];val b=(c[i]+h[i]-o[i])/d[i]
                    near=max(near,min(a,b));far=min(far,max(a,b));if(near>far) return null }
            }
            return near.takeIf { far>=0f }
        }
        return scene.nodes.mapNotNull { n -> distance(n)?.let { n.id to it } }.minByOrNull { it.second }?.first
    }
}
