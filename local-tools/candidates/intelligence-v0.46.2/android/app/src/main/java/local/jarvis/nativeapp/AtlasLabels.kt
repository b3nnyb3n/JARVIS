package local.jarvis.nativeapp

internal data class AtlasRect(val left:Float,val top:Float,val right:Float,val bottom:Float) {
    fun overlaps(b:AtlasRect)=left<b.right && right>b.left && top<b.bottom && bottom>b.top
    fun fits(w:Int,h:Int,gap:Float)=left>=gap && top>=gap && right<=w-gap && bottom<=h-gap &&
        listOf(left,top,right,bottom).all { it.isFinite() }
}
internal data class AtlasLabelSize(val id:String,val width:Int,val height:Int)

/** Measured native controls in view pixels; deterministic selected-first packing, no approximate dp. */
internal fun atlasLabels(frame:AtlasFrame,sizes:List<AtlasLabelSize>,gap:Float):Map<String,AtlasRect> {
    val boxes=frame.scene.nodes.mapNotNull { n -> frame.boxBounds(n)?.let { n.id to it } }.toMap()
    val placed=linkedMapOf<String,AtlasRect>()
    val order=sizes.sortedWith(compareBy<AtlasLabelSize> { if(it.id==frame.scene.selectedId) 0 else 1 }.thenBy { it.id })
    for(s in order) {
        val node=frame.scene.nodes.find { it.id==s.id } ?: continue
        val (x,y)=frame.project(node.center) ?: continue
        if(frame.pick(x,y)!=s.id) continue // Suppress ambiguous/occluded centre anchors.
        val box=boxes[s.id] ?: continue
        val w=s.width.toFloat();val h=s.height.toFloat()
        if(w<=0 || h<=0) continue
        val candidates=listOf(AtlasRect(x-w/2,box.top-gap-h,x+w/2,box.top-gap),
            AtlasRect(x-w/2,box.bottom+gap,x+w/2,box.bottom+gap+h),
            AtlasRect(box.right+gap,y-h/2,box.right+gap+w,y+h/2),
            AtlasRect(box.left-gap-w,y-h/2,box.left-gap,y+h/2))
        candidates.firstOrNull { r -> r.fits(frame.viewWidth,frame.viewHeight,gap) &&
            placed.values.none { it.overlaps(r) } && boxes.none { (id,b) -> id!=s.id && b.overlaps(r) }
        }?.let { placed[s.id]=it }
    }
    return placed
}

internal fun atlasIncidentEdges(scene:AtlasScene)=scene.relations.filter { it.from==scene.selectedId || it.to==scene.selectedId }.toSet()
