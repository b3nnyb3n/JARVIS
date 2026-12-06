package local.jarvis.nativeapp

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.MotionEvent
import android.view.View
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import java.security.MessageDigest
import java.util.concurrent.Executors

/** ViewModel-owned bounded decoder. All publication is on the UI thread and rechecks current ownership. */
internal class DocumentImages(context:Context,private val model:DocumentPresentation) {
    private val assets=context.applicationContext.assets
    private val worker=Executors.newSingleThreadExecutor()
    private val main=Handler(Looper.getMainLooper())
    var bitmap by mutableStateOf<Bitmap?>(null);private set
    var loaded by mutableStateOf<DocumentRequest?>(null);private set
    var status by mutableStateOf("Drawing not open.");private set
    private var wanted:DocumentRequest?=null
    private var closed=false
    private val queue=LatestDocumentQueue<Bitmap>({ worker.execute(it) },{ main.post(it) },{ r ->
        val bytes=assets.open(r.source.asset).use { input ->
            val out=java.io.ByteArrayOutputStream();val chunk=ByteArray(4096)
            while(true) { val n=input.read(chunk,0,minOf(chunk.size,65537-out.size()));if(n<0) break
                out.write(chunk,0,n);require(out.size()<=65536) { "Encoded drawing exceeds limit" } }
            out.toByteArray()
        }
        val digest=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it.toInt() and 255) }
        require(digest==r.source.sha256) { "Drawing identity mismatch" }
        val bounds=BitmapFactory.Options().apply { inJustDecodeBounds=true;inScaled=false }
        BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
        require(bounds.outWidth==800 && bounds.outHeight==600 && bounds.outMimeType=="image/png") { "Drawing bounds mismatch" }
        val options=BitmapFactory.Options().apply { inPreferredConfig=Bitmap.Config.ARGB_8888;inScaled=false }
        val decoded=BitmapFactory.decodeByteArray(bytes,0,bytes.size,options) ?: error("Drawing decode failed")
        if(decoded.width!=800 || decoded.height!=600 || decoded.config!=Bitmap.Config.ARGB_8888) { decoded.recycle();error("Unexpected decoded drawing") }
        decoded
    },{ r,result ->
        if(!closed && wanted==r && model.owns(r)) {
            // Published pixels may still be referenced by a hardware View display list.
            // Drop our reference; Android retires those pixels after its references end.
            bitmap=result.getOrNull();loaded=if(result.isSuccess)r else null
            status=if(result.isSuccess) "Verified ${r.source.revision} drawing · 800 × 600 pixels" else "Drawing unavailable. Use the source and region controls below."
        } else result.getOrNull()?.recycle()
    })
    fun request(r:DocumentRequest?) {
        if(closed || wanted==r) return
        wanted=r;bitmap=null;loaded=null
        status=if(r==null) "Drawing not visible." else "Verifying exact ${r.source.revision} drawing…"
        queue.request(r)
    }
    fun close() { request(null);closed=true;worker.shutdown() }
}

internal class DocumentSurface(context:Context,private val owner:JarvisViewModel):View(context) {
    private val paint=Paint(Paint.ANTI_ALIAS_FLAG)
    private val model get()=owner.document
    private val batch=object:DocumentInputBatch {
        var event:MotionEvent?=null
        var pointerIndex=0
        private var selectedIndex=-1
        private val coords=MotionEvent.PointerCoords()
        fun attach(value:MotionEvent,index:Int) { event=value;pointerIndex=index;selectedIndex=-1 }
        private fun select(index:Int) {
            if(selectedIndex==index) return
            val e=event!!
            if(index<e.historySize) e.getHistoricalPointerCoords(pointerIndex,index,coords)
            else e.getPointerCoords(pointerIndex,coords)
            selectedIndex=index
        }
        override val count get()=event!!.historySize+1
        override fun isResampled(index:Int):Boolean { select(index);return Build.VERSION.SDK_INT>=35 && coords.isResampled }
        override fun x(index:Int):Float { select(index);return coords.x }
        override fun y(index:Int):Float { select(index);return coords.y }
        override fun pressure(index:Int):Float { select(index);return coords.pressure }
        override fun time(index:Int)=event!!.let { if(index<it.historySize) it.getHistoricalEventTime(index) else it.eventTime }
    }
    init { isFocusable=false;importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_NO
        // Equivalent named source/region/annotation controls are native Compose semantics outside this view.
    }
    override fun onSizeChanged(w:Int,h:Int,oldw:Int,oldh:Int) { super.onSizeChanged(w,h,oldw,oldh);model.changeTransform(model.transform.copy(width=w,height=h)) }
    override fun onDraw(canvas:Canvas) {
        super.onDraw(canvas);canvas.drawColor(0xffe8edf4.toInt())
        val r=model.request ?: return;val image=owner.documentImages.bitmap ?: return
        if(owner.documentImages.loaded!=r || !model.owns(r)) return
        val t=model.transform;if(!t.valid) return
        canvas.save();canvas.clipRect(0,0,width,height);canvas.translate(width/2f,height/2f)
        canvas.scale(t.scale,t.scale);canvas.rotate(t.turn*90f);canvas.translate(-400f,-300f)
        paint.style=Paint.Style.FILL;paint.alpha=255;canvas.drawBitmap(image,0f,0f,paint)
        fun rectangle(rect:PageRect,color:Int) { paint.style=Paint.Style.STROKE;paint.color=color;paint.strokeWidth=2f;canvas.drawRect(rect.left,rect.top,rect.right,rect.bottom,paint) }
        model.selectedRegion?.let { rectangle(it,0xffb35400.toInt()) }
        fun stroke(samples:List<InkSample>,brush:InkBrush) {
            paint.style=Paint.Style.STROKE;paint.color=brush.color;paint.strokeWidth=brush.size;paint.strokeCap=Paint.Cap.ROUND
            if(samples.size==1) canvas.drawPoint(samples[0].x,samples[0].y,paint)
            for(i in 1 until samples.size) { val a=samples[i-1];val b=samples[i];canvas.drawLine(a.x,a.y,b.x,b.y,paint) }
        }
        for(mark in model.marks) if(mark.scope==r.scope && mark.source==r.source) {
            mark.region?.let { rectangle(it,0xff456b37.toInt()) } ?: stroke(mark.samples,mark.brush!!)
        }
        model.visibleGesture()?.let { a ->
            val points=a.buffer
            if(a.binding.mode==DocumentMode.INK) {
                paint.style=Paint.Style.STROKE;paint.color=a.binding.brush.color
                paint.strokeWidth=a.binding.brush.size;paint.strokeCap=Paint.Cap.ROUND
                if(points.size==1) canvas.drawPoint(points.x(0),points.y(0),paint)
                for(i in 1 until points.size) canvas.drawLine(points.x(i-1),points.y(i-1),points.x(i),points.y(i),paint)
            } else if(points.size>1) {
                val last=points.size-1
                paint.style=Paint.Style.STROKE;paint.color=0xffb35400.toInt();paint.strokeWidth=2f
                canvas.drawRect(minOf(points.x(0),points.x(last)),minOf(points.y(0),points.y(last)),
                    maxOf(points.x(0),points.x(last)),maxOf(points.y(0),points.y(last)),paint)
            }
        };canvas.restore()
    }
    override fun onTouchEvent(event:MotionEvent):Boolean {
        val r=model.request ?: return false
        if(event.actionMasked==MotionEvent.ACTION_CANCEL) { model.cancel("Touch stream canceled; draft discarded.");parent?.requestDisallowInterceptTouchEvent(false);invalidate();return true }
        if(event.actionMasked==MotionEvent.ACTION_DOWN) {
            if(owner.documentImages.loaded!=r || !model.owns(r)) return false
            batch.attach(event,0)
            val accepted=try { model.beginBatch(event.getPointerId(0),event.getToolType(0),batch,Build.VERSION.SDK_INT>=35) }
                finally { batch.event=null }
            parent?.requestDisallowInterceptTouchEvent(accepted);invalidate();return accepted
        }
        val a=model.active ?: return false
        if(event.actionMasked==MotionEvent.ACTION_POINTER_UP && event.getPointerId(event.actionIndex)!=a.binding.pointer) return true
        if((event.actionMasked==MotionEvent.ACTION_UP || event.actionMasked==MotionEvent.ACTION_POINTER_UP) &&
            event.flags and MotionEvent.FLAG_CANCELED!=0) {
            model.pointerCanceled(event.getPointerId(event.actionIndex));parent?.requestDisallowInterceptTouchEvent(false);invalidate();return true
        }
        val index=event.findPointerIndex(a.binding.pointer)
        if(index<0) { model.cancel("Active pointer disappeared; draft discarded.");parent?.requestDisallowInterceptTouchEvent(false);invalidate();return true }
        if(event.actionMasked==MotionEvent.ACTION_MOVE || event.actionMasked==MotionEvent.ACTION_UP || event.actionMasked==MotionEvent.ACTION_POINTER_UP) {
            batch.attach(event,index)
            try { model.appendBatch(a.binding.pointer,batch) } finally { batch.event=null }
            if(event.actionMasked!=MotionEvent.ACTION_MOVE) { model.commit(a.binding.pointer);performClick() }
        }
        if(model.active==null) parent?.requestDisallowInterceptTouchEvent(false)
        invalidate();return true
    }
    override fun performClick():Boolean { super.performClick();return true }
    fun refresh() { if(model.active==null) parent?.requestDisallowInterceptTouchEvent(false);invalidate() }
    override fun onDetachedFromWindow() { model.cancel();parent?.requestDisallowInterceptTouchEvent(false);super.onDetachedFromWindow() }
}
