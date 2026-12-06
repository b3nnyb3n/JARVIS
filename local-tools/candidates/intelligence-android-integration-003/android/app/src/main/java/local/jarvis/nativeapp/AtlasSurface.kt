package local.jarvis.nativeapp

import android.annotation.SuppressLint
import android.content.Context
import android.opengl.GLES30 as GL
import android.opengl.GLSurfaceView
import android.opengl.Matrix
import android.os.SystemClock
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.SurfaceHolder
import android.view.ViewConfiguration
import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.microedition.khronos.egl.EGL10
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.abs
import kotlin.math.min

/** Owns only a public Android graphics surface. No provider, Store, journal or transport. */
@SuppressLint("ViewConstructor", "ClickableViewAccessibility")
internal class AtlasSurface(context: Context, private val selected: (AtlasScope,String)->Unit,
    private val unavailable: ()->Unit, private val rendered: (AtlasFrame?)->Unit,
    initialCamera:AtlasCamera, fitInitially:Boolean, private val cameraChanged:(AtlasCamera)->Unit) : GLSurfaceView(context) {
    private val lock=Any()
    private val gate=AtlasPickGate()
    private val surfaceState=AtlasSurfaceState()
    private val liveness=AtlasLiveness()
    private val gesture=AtlasGestureSession()
    private var glMapping:AtlasMapping?=null
    private var timeout:Runnable?=null
    private var scene: AtlasScene?=null
    private var camera=initialCamera
    private var needsFit=fitInitially
    private var surfaceEpoch=0L
    private var cameraEpoch=0L
    private var sceneEpoch=0L
    private var hostActive=false
    private var inViewport=false
    @Volatile private var active=false
    @Volatile private var released=false
    @Volatile private var failed=false
    @Volatile private var drawn: AtlasFrame?=null
    private var downFrame: AtlasFrame?=null
    private var downTicket: AtlasPickTicket?=null
    private var downX=0f;private var downY=0f
    private var lastX=0f;private var lastY=0f
    private var dragged=false
    private var touchDownTime=0L
    private val slop=ViewConfiguration.get(context).scaledTouchSlop
    private val scale=ScaleGestureDetector(context,object:ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScale(detector: ScaleGestureDetector):Boolean {
            dragged=true;changeCamera { it.zoom(1f/detector.scaleFactor) };return true
        }
    })
    init {
        contentDescription="Recorded native 3D Atlas. Drag to orbit, pinch to zoom. Camera buttons and the entity list are also available."
        setEGLContextClientVersion(3)
        setEGLConfigChooser { egl,display ->
            val attrs=intArrayOf(EGL10.EGL_RED_SIZE,8,EGL10.EGL_GREEN_SIZE,8,EGL10.EGL_BLUE_SIZE,8,
                EGL10.EGL_ALPHA_SIZE,8,EGL10.EGL_DEPTH_SIZE,16,EGL10.EGL_SURFACE_TYPE,EGL10.EGL_WINDOW_BIT,
                0x3040,0x0040,EGL10.EGL_NONE) // Public EGL_RENDERABLE_TYPE / ES3_BIT_KHR.
            val count=IntArray(1)
            check(egl.eglChooseConfig(display,attrs,null,0,count) && count[0]>0)
            val configs=arrayOfNulls<EGLConfig>(count[0])
            check(egl.eglChooseConfig(display,attrs,configs,configs.size,count))
            configs[0] ?: error("No depth surface")
        }
        setRenderer(SceneRenderer())
        // Queue before this constructed View can receive a SurfaceHolder callback. This covers
        // EGL startup failures that occur before config selection. Never install a global handler.
        installThreadHandler()
        renderMode=RENDERMODE_WHEN_DIRTY
    }
    private fun installThreadHandler()=queueEvent {
        Thread.currentThread().uncaughtExceptionHandler=Thread.UncaughtExceptionHandler { _,_ -> fail(glMapping?.epoch) }
    }
    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        installThreadHandler()
    }
    private fun key()=scene?.let { AtlasFrameKey(it.scope,surfaceEpoch,surfaceState.epoch,cameraEpoch,sceneEpoch) }
    private fun invalidateInput() { gate.update(null,false);drawn=null }
    private fun requestFrame() {
        timeout?.let { removeCallbacks(it) }
        val ticket=synchronized(lock) { if(active && !failed && !released) liveness.request(surfaceState.epoch) else null } ?: return
        timeout=Runnable {
            val expired=synchronized(lock) {
                active && !released && !failed && surfaceState.epoch==ticket.epoch && liveness.expire(ticket)
            }
            if(expired) fail(ticket.epoch,ticket)
        }.also { postDelayed(it,5000) }
        requestRender()
    }
    private fun acknowledgeGeometry() {
        val desired=synchronized(lock) { surfaceState.desired() }
        if(desired!=null && needsFit) {
            val fitted=synchronized(lock) { scene?.let { camera.fit(it.nodes,desired.bufferWidth,desired.bufferHeight) } }
            if(fitted!=null) { needsFit=false;changeCamera { fitted } }
        }
        if(desired!=null) queueEvent {
            // Runs after any already executing renderer callbacks. A size callback alone never
            // acknowledges a UI generation, including same-size surface recreation.
            synchronized(lock) { if(surfaceState.acknowledge(desired)) glMapping=desired }
            requestRender()
        }
        if(active) requestFrame()
    }
    fun updateScene(value: AtlasScene) {
        val changed=synchronized(lock) {
            if(scene==value) false else { scene=value;sceneEpoch++;invalidateInput();true }
        }
        if(changed) { rendered(null);if(active) requestFrame() }
    }
    fun host(value:Boolean) { hostActive=value;visibilityChanged() }
    fun viewportVisible(value:Boolean) { inViewport=value;visibilityChanged() }
    private fun visibilityChanged() {
        val next=hostActive && inViewport && !released && !failed
        if(next==active) return
        if(!next) cancelGesture()
        synchronized(lock) { active=next;surfaceState.visible(next);liveness.cancel();invalidateInput() }
        timeout?.let { removeCallbacks(it) };rendered(null)
        if(next) { onResume();acknowledgeGeometry() } else onPause()
    }
    fun release() {
        cancelGesture()
        released=true;visibilityChanged();timeout?.let { removeCallbacks(it) }
        synchronized(lock) { liveness.cancel();surfaceState.destroyed();invalidateInput() }
    }
    fun selectLabel(frame:AtlasFrame,id:String) {
        val ticket=gate.begin(frame.key) ?: return
        if(frame.scene.nodes.any { it.id==id } && gate.accept(ticket)) selected(frame.scene.scope,id)
    }
    fun changeCamera(transform:(AtlasCamera)->AtlasCamera) {
        synchronized(lock) { camera=transform(camera);cameraEpoch++;invalidateInput() }
        rendered(null)
        cameraChanged(camera)
        if(active) requestFrame()
    }
    fun resetView() {
        val fitted=synchronized(lock) {
            val mapping=surfaceState.desired();val s=scene
            if(mapping!=null && s!=null) AtlasCamera().fit(s.nodes,mapping.bufferWidth,mapping.bufferHeight) else AtlasCamera()
        }
        changeCamera { fitted }
    }
    /** Focus only a still-current rendered frame; invalidate picking exactly like other camera changes. */
    fun focusView(frame:AtlasFrame,related:Boolean):Boolean {
        synchronized(lock) {
            if(!active || failed || released || drawn!=frame || key()!=frame.key || scene!=frame.scene) return false
            val nodes=atlasFocusNodes(frame.scene,related)
            if(nodes.isEmpty()) return false
            camera=camera.focus(nodes,frame.width,frame.height)
            cameraEpoch++;invalidateInput()
        }
        rendered(null);cameraChanged(camera)
        if(active) requestFrame()
        return true
    }
    fun restoreOverview(frame:AtlasFrame):Boolean {
        synchronized(lock) {
            if(!active || failed || released || drawn!=frame || key()!=frame.key || scene!=frame.scene) return false
            camera=AtlasCamera().fit(frame.scene.nodes,frame.width,frame.height)
            cameraEpoch++;invalidateInput()
        }
        rendered(null);cameraChanged(camera)
        if(active) requestFrame()
        return true
    }
    override fun surfaceCreated(holder:SurfaceHolder) {
        cancelGesture()
        synchronized(lock) { surfaceState.created();invalidateInput();liveness.cancel() }
        rendered(null);super.surfaceCreated(holder);acknowledgeGeometry()
    }
    override fun surfaceChanged(holder:SurfaceHolder,format:Int,w:Int,h:Int) {
        cancelGesture()
        synchronized(lock) { surfaceState.bufferSize(w,h);invalidateInput();liveness.cancel() }
        rendered(null);super.surfaceChanged(holder,format,w,h);acknowledgeGeometry()
    }
    override fun surfaceDestroyed(holder:SurfaceHolder) {
        cancelGesture()
        // Invalidate at destruction, not only when the next GL context eventually appears.
        synchronized(lock) { surfaceState.destroyed();invalidateInput();liveness.cancel() }
        timeout?.let { removeCallbacks(it) };rendered(null)
        super.surfaceDestroyed(holder)
    }
    override fun onSizeChanged(w:Int,h:Int,oldw:Int,oldh:Int) {
        cancelGesture()
        synchronized(lock) { surfaceState.viewSize(w,h);invalidateInput();liveness.cancel() }
        rendered(null)
        super.onSizeChanged(w,h,oldw,oldh)
        acknowledgeGeometry()
    }
    private fun fail(epoch:Long?,expiredDemand:AtlasDemand?=null) {
        // A late failure from a paused/released/old surface cannot replace a newer view.
        post {
            val apply=synchronized(lock) {
                if(!active || released || failed || epoch!=surfaceState.epoch ||
                    (expiredDemand!=null && !liveness.commitExpiry(expiredDemand))) false else {
                    failed=true;active=false;surfaceState.visible(false);liveness.cancel();invalidateInput();true
                }
            }
            if(apply) { cancelGesture();timeout?.let { removeCallbacks(it) };rendered(null);unavailable() }
        }
    }
    override fun performClick():Boolean { super.performClick();return true }
    private fun finishGesture() {
        parent?.requestDisallowInterceptTouchEvent(false)
        gate.cancelInteraction();downFrame=null;downTicket=null;dragged=false
    }
    private fun cancelGesture() {
        gesture.cancel({
            val event=MotionEvent.obtain(touchDownTime,SystemClock.uptimeMillis(),MotionEvent.ACTION_CANCEL,lastX,lastY,0)
            try { scale.onTouchEvent(event) } finally { event.recycle() }
        },::finishGesture)
    }
    override fun onTouchEvent(event:MotionEvent):Boolean {
        val start=event.actionMasked==MotionEvent.ACTION_DOWN
        val terminal=event.actionMasked==MotionEvent.ACTION_UP || event.actionMasked==MotionEvent.ACTION_CANCEL
        if(start) cancelGesture()
        val frame=if(start) drawn else null
        val ticket=if(start && active) frame?.let { gate.begin(it.key) } else null
        return gesture.dispatch(start,terminal,active && frame!=null && ticket!=null,{
            if(start) {
                parent?.requestDisallowInterceptTouchEvent(true)
                downX=event.x;downY=event.y;lastX=event.x;lastY=event.y;dragged=false
                touchDownTime=event.downTime;downFrame=frame;downTicket=ticket
            }
            // Always deliver an admitted sequence through UP/CANCEL, including redraw gaps.
            scale.onTouchEvent(event)
            when(event.actionMasked) {
            MotionEvent.ACTION_POINTER_DOWN -> { dragged=true;gate.cancelInteraction() }
            MotionEvent.ACTION_POINTER_UP -> {
                dragged=true
                val remaining=if(event.actionIndex==0) 1 else 0
                if(remaining<event.pointerCount) { lastX=event.getX(remaining);lastY=event.getY(remaining) }
            }
            MotionEvent.ACTION_MOVE -> if(event.pointerCount==1 && !scale.isInProgress) {
                if(abs(event.x-downX)+abs(event.y-downY)>slop) dragged=true
                if(dragged) changeCamera { it.orbit(-(event.x-lastX)*.006f,(event.y-lastY)*.006f) }
                lastX=event.x;lastY=event.y
            }
            MotionEvent.ACTION_UP -> {
                val frame=downFrame;val ticket=downTicket
                if(!dragged && frame!=null && ticket!=null) {
                    val id=frame.pick(event.x,event.y)
                    // UI selection is checked against both view generations and the current Workbench owner.
                    if(id!=null && gate.accept(ticket)) selected(frame.scene.scope,id)
                    performClick()
                }
            }
            }
        },::finishGesture)
    }
    private inner class SceneRenderer:Renderer {
        private var program=0
        private var cube=0;private var edges=0
        private var vpUniform=0;private var modelUniform=0;private var colourUniform=0
        private var edgeScene:AtlasScene?=null
        private var labelledKey:AtlasFrameKey?=null
        private var glWidth=0;private var glHeight=0
        private var probedDemand:AtlasDemand?=null
        private val projection=FloatArray(16);private val view=FloatArray(16)
        private val vp=FloatArray(16);private val model=FloatArray(16)
        override fun onSurfaceCreated(gl:GL10?,config:EGLConfig?) {
            try {
                check(GL.glGetString(GL.GL_VERSION)?.contains("OpenGL ES 3")==true)
                val depth=IntArray(1);GL.glGetIntegerv(GL.GL_DEPTH_BITS,depth,0);check(depth[0]>=16)
                program=buildProgram();vpUniform=GL.glGetUniformLocation(program,"viewProjection")
                modelUniform=GL.glGetUniformLocation(program,"model");colourUniform=GL.glGetUniformLocation(program,"colour")
                val buffers=IntArray(2);GL.glGenBuffers(2,buffers,0);cube=buffers[0];edges=buffers[1]
                upload(cube,cubeVertices());edgeScene=null;labelledKey=null
                GL.glEnable(GL.GL_DEPTH_TEST);GL.glClearColor(.025f,.04f,.07f,1f)
                synchronized(lock) { surfaceEpoch++;invalidateInput() }
            } catch(_:RuntimeException) { fail(glMapping?.epoch) }
        }
        override fun onSurfaceChanged(gl:GL10?,width:Int,height:Int) {
            GL.glViewport(0,0,width,height)
            glWidth=width;glHeight=height
        }
        override fun onDrawFrame(gl:GL10?) {
            val frame=synchronized(lock) {
                val s=scene;val k=key();val mapping=glMapping
                if(!active || failed || s==null || k==null || !surfaceState.ready(mapping,glWidth,glHeight)) null
                else AtlasFrame(s,camera,k,mapping!!.bufferWidth,mapping.bufferHeight,mapping.viewWidth,mapping.viewHeight)
            } ?: return
            try {
                GL.glClear(GL.GL_COLOR_BUFFER_BIT or GL.GL_DEPTH_BUFFER_BIT)
                val c=frame.camera;val eye=c.eye;val t=c.target;val up=c.up
                Matrix.perspectiveM(projection,0,45f,frame.width.toFloat()/frame.height,.1f,100f)
                Matrix.setLookAtM(view,0,eye.x,eye.y,eye.z,t.x,t.y,t.z,up.x,up.y,up.z)
                Matrix.multiplyMM(vp,0,projection,0,view,0)
                GL.glUseProgram(program);GL.glUniformMatrix4fv(vpUniform,1,false,vp,0)
                bind(cube)
                for(node in frame.scene.nodes) {
                    Matrix.setIdentityM(model,0);Matrix.translateM(model,0,node.center.x,node.center.y,node.center.z)
                    Matrix.scaleM(model,0,node.half.x,node.half.y,node.half.z)
                    GL.glUniformMatrix4fv(modelUniform,1,false,model,0)
                    val col=if(node.id==frame.scene.selectedId) node.colour*1.15f else node.colour
                    GL.glUniform3f(colourUniform,col.x,col.y,col.z);GL.glDrawArrays(GL.GL_TRIANGLES,0,36)
                }
                if(edgeScene?.scope?.entityIds!=frame.scene.scope.entityIds || edgeScene?.relations!=frame.scene.relations) {
                    upload(edges,edgeVertices(frame.scene));edgeScene=frame.scene
                }
                bind(edges);Matrix.setIdentityM(model,0);GL.glUniformMatrix4fv(modelUniform,1,false,model,0)
                val incident=atlasIncidentEdges(frame.scene)
                frame.scene.relations.forEachIndexed { index,edge ->
                    val col=when(edge.kind) {
                        RelationKind.ASSOCIATED_TASK -> AtlasVec(.65f,.7f,.78f)
                        RelationKind.USED_SOURCE -> AtlasVec(.35f,.72f,1f)
                        RelationKind.USED_ROUTE -> AtlasVec(.69f,.53f,.91f)
                        RelationKind.SUPERSEDES -> AtlasVec(.95f,.63f,.18f)
                    }
                    val emphasis=if(frame.scene.selectedId==null) 1f else if(edge in incident) 1.2f else .48f
                    GL.glUniform3f(colourUniform,col.x*emphasis,col.y*emphasis,col.z*emphasis);GL.glDrawArrays(GL.GL_LINES,index*6,6)
                }
                check(GL.glGetError()==GL.GL_NO_ERROR)
                val demand=synchronized(lock) { liveness.current() }
                if(demand!=null && demand!=probedDemand) {
                    // One bounded follow-up draw checks liveness after framework swap handling.
                    // It is not a presentation acknowledgment and creates no idle render loop.
                    probedDemand=demand;requestRender();return
                }
                synchronized(lock) {
                    if(active && key()==frame.key && surfaceState.ready(glMapping,glWidth,glHeight)) {
                        drawn=frame;gate.update(frame.key,true)
                        if(demand!=null) liveness.complete(demand)
                    }
                }
                if(labelledKey!=frame.key) {
                    labelledKey=frame.key
                    post { if(synchronized(lock) { active && !released && key()==frame.key }) rendered(frame) }
                }
                // Submission snapshot only. No presentation/FPS telemetry is inferred.
            } catch(_:RuntimeException) { fail(glMapping?.epoch) }
        }
        private fun bind(buffer:Int) {
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER,buffer)
            GL.glEnableVertexAttribArray(0);GL.glEnableVertexAttribArray(1)
            GL.glVertexAttribPointer(0,3,GL.GL_FLOAT,false,24,0);GL.glVertexAttribPointer(1,3,GL.GL_FLOAT,false,24,12)
        }
        private fun upload(buffer:Int,data:FloatArray) {
            val bytes=ByteBuffer.allocateDirect(data.size*4).order(ByteOrder.nativeOrder()).asFloatBuffer()
            bytes.put(data).position(0);GL.glBindBuffer(GL.GL_ARRAY_BUFFER,buffer)
            GL.glBufferData(GL.GL_ARRAY_BUFFER,data.size*4,bytes,GL.GL_STATIC_DRAW)
        }
        private fun buildProgram():Int {
            fun shader(type:Int,source:String):Int {
                val id=GL.glCreateShader(type);GL.glShaderSource(id,source);GL.glCompileShader(id)
                val ok=IntArray(1);GL.glGetShaderiv(id,GL.GL_COMPILE_STATUS,ok,0)
                if(ok[0]==0) { GL.glDeleteShader(id);error("Shader unavailable") };return id
            }
            val vertex=shader(GL.GL_VERTEX_SHADER,"""#version 300 es
                layout(location=0) in vec3 position; layout(location=1) in vec3 normal;
                uniform mat4 viewProjection; uniform mat4 model; out vec3 n;
                void main(){ n=normalize(mat3(model)*normal); gl_Position=viewProjection*model*vec4(position,1.0); }
            """.trimIndent())
            var fragment=0;var p=0
            try {
                fragment=shader(GL.GL_FRAGMENT_SHADER,"""#version 300 es
                    precision mediump float; in vec3 n; uniform vec3 colour; out vec4 pixel;
                    void main(){float light=0.45+0.55*max(dot(normalize(n),normalize(vec3(0.4,0.8,0.6))),0.0);pixel=vec4(colour*light,1.0);}
                """.trimIndent())
                p=GL.glCreateProgram();GL.glAttachShader(p,vertex);GL.glAttachShader(p,fragment);GL.glLinkProgram(p)
                val ok=IntArray(1);GL.glGetProgramiv(p,GL.GL_LINK_STATUS,ok,0);check(ok[0]!=0);return p
            } catch(e:RuntimeException) { if(p!=0) GL.glDeleteProgram(p);throw e }
            finally { GL.glDeleteShader(vertex);if(fragment!=0) GL.glDeleteShader(fragment) }
        }
    }
    private fun cubeVertices():FloatArray {
        val values=ArrayList<Float>(216)
        fun face(n:AtlasVec,a:AtlasVec,b:AtlasVec,c:AtlasVec,d:AtlasVec) {
            for(v in listOf(a,b,c,a,c,d)) values.addAll(listOf(v.x,v.y,v.z,n.x,n.y,n.z))
        }
        for(sign in listOf(-1f,1f)) {
            face(AtlasVec(sign,0f,0f),AtlasVec(sign,-1f,-1f),AtlasVec(sign,1f,-1f),AtlasVec(sign,1f,1f),AtlasVec(sign,-1f,1f))
            face(AtlasVec(0f,sign,0f),AtlasVec(-1f,sign,-1f),AtlasVec(1f,sign,-1f),AtlasVec(1f,sign,1f),AtlasVec(-1f,sign,1f))
            face(AtlasVec(0f,0f,sign),AtlasVec(-1f,-1f,sign),AtlasVec(1f,-1f,sign),AtlasVec(1f,1f,sign),AtlasVec(-1f,1f,sign))
        }
        return values.toFloatArray()
    }
    private fun edgeVertices(s:AtlasScene):FloatArray {
        val values=ArrayList<Float>();val nodes=s.nodes.associateBy { it.id }
        fun exit(n:AtlasNode,d:AtlasVec):Float = min(
            if(abs(d.x)>.00001f) n.half.x/abs(d.x) else Float.POSITIVE_INFINITY,
            min(if(abs(d.y)>.00001f) n.half.y/abs(d.y) else Float.POSITIVE_INFINITY,
                if(abs(d.z)>.00001f) n.half.z/abs(d.z) else Float.POSITIVE_INFINITY))
        for(e in s.relations) {
            val a=nodes.getValue(e.from);val b=nodes.getValue(e.to);val d=(b.center-a.center).unit()
            val start=a.center+d*(exit(a,d)+.04f);val end=b.center-d*(exit(b,d)+.04f)
            val side=d.cross(if(abs(d.y)>.9f) AtlasVec(1f,0f,0f) else AtlasVec(0f,1f,0f)).unit()*.16f
            for(v in listOf(start,end,end,end-d*.32f+side,end,end-d*.32f-side))
                values.addAll(listOf(v.x,v.y,v.z,0f,1f,0f))
        }
        return values.toFloatArray()
    }
}
